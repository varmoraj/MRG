from __future__ import annotations
import csv, io, os, random, sqlite3, threading, uuid, sys, webbrowser
from datetime import datetime, timezone
from pathlib import Path
import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, make_response, redirect, render_template, request, url_for
from openpyxl import load_workbook
from werkzeug.utils import secure_filename

load_dotenv()
APP_DATA=Path(os.getenv("LOCALAPPDATA",str(Path.home()))) / "MRG"
DB=Path(os.getenv("DATABASE_PATH",str(APP_DATA/"mrg.sqlite3")))
UPLOADS=Path(os.getenv("UPLOAD_DIR",str(APP_DATA/"uploads")))
RESOURCE_DIR=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))
DB.parent.mkdir(parents=True,exist_ok=True); UPLOADS.mkdir(parents=True,exist_ok=True)
app=Flask(__name__,template_folder=str(RESOURCE_DIR/"templates"),static_folder=str(RESOURCE_DIR/"static"))
app.secret_key=os.getenv("APP_SECRET_KEY","local-secret-change-me")
app.config["MAX_CONTENT_LENGTH"]=15*1024*1024
stop=threading.Event(); lock=threading.Lock(); started=False

def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def con():
 c=sqlite3.connect(DB,timeout=20); c.row_factory=sqlite3.Row; return c
def init_db():
 with con() as c:
  c.executescript("""
  CREATE TABLE IF NOT EXISTS guests(id TEXT PRIMARY KEY,name TEXT NOT NULL,phone TEXT NOT NULL,invite_type TEXT DEFAULT '',opted_in INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS sends(id TEXT PRIMARY KEY,guest_id TEXT NOT NULL,message TEXT NOT NULL,pdf_name TEXT,status TEXT NOT NULL DEFAULT 'draft',provider_id TEXT,error TEXT,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,FOREIGN KEY(guest_id) REFERENCES guests(id));
  CREATE INDEX IF NOT EXISTS send_status_idx ON sends(status,created_at);
  CREATE TABLE IF NOT EXISTS config(key TEXT PRIMARY KEY,value TEXT NOT NULL);
  """)
  c.execute("INSERT OR IGNORE INTO config VALUES('template',?)",("નમસ્તે {{NAME}},\n{{INVITATION_TYPE}}\nઆપને હાર્દિક આમંત્રણ છે. જોડાયેલ PDF જુઓ.",))
  c.execute("INSERT OR IGNORE INTO config VALUES('pdf_name','')")
def cfg(k,d=""):
 with con() as c:
  r=c.execute("SELECT value FROM config WHERE key=?",(k,)).fetchone(); return r["value"] if r else d
def setcfg(k,v):
 with con() as c:c.execute("INSERT INTO config VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(k,v))
def phone(v):
 d="".join(x for x in str(v or "") if x.isdigit()); return "91"+d if len(d)==10 else d
def live():
 return os.getenv("WHATSAPP_ENABLED","false").lower()=="true" and all(os.getenv(k) for k in ("WHATSAPP_ACCESS_TOKEN","WHATSAPP_PHONE_NUMBER_ID","WHATSAPP_TEMPLATE_NAME"))
def text_for(t,g): return t.replace("{{NAME}}",g["name"]).replace("{{INVITATION_TYPE}}",g["invite_type"] or "")
def cloud_send(to,msg,pdf_name):
 token=os.getenv("WHATSAPP_ACCESS_TOKEN",""); pid=os.getenv("WHATSAPP_PHONE_NUMBER_ID","")
 template=os.getenv("WHATSAPP_TEMPLATE_NAME",""); lang=os.getenv("WHATSAPP_TEMPLATE_LANGUAGE","en_US")
 pdf=UPLOADS/secure_filename(pdf_name or "")
 if not live() or not pdf.is_file() or pdf.suffix.lower()!=".pdf": raise RuntimeError("Official API, approved template and PDF required.")
 headers={"Authorization":"Bearer "+token}
 with pdf.open("rb") as f:
  up=requests.post(f"https://graph.facebook.com/v23.0/{pid}/media",headers=headers,data={"messaging_product":"whatsapp"},files={"file":(pdf.name,f,"application/pdf")},timeout=60)
 if up.status_code in (429,503): raise RuntimeError("RATE_LIMIT: media upload throttled")
 up.raise_for_status(); media_id=up.json().get("id")
 if not media_id: raise RuntimeError("WhatsApp media upload returned no ID")
 payload={"messaging_product":"whatsapp","to":to,"type":"template","template":{"name":template,"language":{"code":lang},"components":[{"type":"header","parameters":[{"type":"document","document":{"id":media_id,"filename":pdf.name}}]},{"type":"body","parameters":[{"type":"text","text":msg[:1024]}]}]}}
 r=requests.post(f"https://graph.facebook.com/v23.0/{pid}/messages",headers={**headers,"Content-Type":"application/json"},json=payload,timeout=60)
 if r.status_code in (429,503): raise RuntimeError("RATE_LIMIT: message endpoint throttled")
 r.raise_for_status(); return (r.json().get("messages") or [{}])[0].get("id")
def worker():
 lo=max(60,int(os.getenv("QUEUE_MIN_INTERVAL_SECONDS","90"))); hi=max(lo,int(os.getenv("QUEUE_MAX_INTERVAL_SECONDS","180")))
 while not stop.is_set():
  with con() as c:
   row=c.execute("SELECT s.*,g.phone,g.opted_in FROM sends s JOIN guests g ON g.id=s.guest_id WHERE s.status='queued' ORDER BY s.created_at LIMIT 1").fetchone()
   if row and not row["opted_in"]:
    c.execute("UPDATE sends SET status='blocked_no_optin',error=?,updated_at=? WHERE id=?",("Recipient opt-in not recorded.",now(),row["id"])); row=None
  if not row: stop.wait(4); continue
  if not live():
   with con() as c:c.execute("UPDATE sends SET status='preview_only',error=?,updated_at=? WHERE id=?",("Dry-run: configure Official WhatsApp Cloud API locally.",now(),row["id"]))
   continue
  try:
   mid=cloud_send(row["phone"],row["message"],row["pdf_name"])
   with con() as c:c.execute("UPDATE sends SET status='submitted',provider_id=?,error=NULL,updated_at=? WHERE id=?",(mid,now(),row["id"]))
  except Exception as e:
   status="paused" if "RATE_LIMIT" in str(e) or "quality" in str(e).lower() else "failed"
   with con() as c:
    c.execute("UPDATE sends SET status=?,error=?,updated_at=? WHERE id=?",(status,str(e)[:1000],now(),row["id"]))
    if status=="paused":c.execute("UPDATE sends SET status='paused' WHERE status='queued'")
   if status=="paused":stop.wait(60)
  stop.wait(random.randint(lo,hi))
def start_worker():
 global started
 with lock:
  if not started:threading.Thread(target=worker,daemon=True,name="mrg-send-queue").start();started=True
@app.get("/")
def home():
 with con() as c:
  guests=c.execute("SELECT g.*,(SELECT status FROM sends WHERE guest_id=g.id ORDER BY updated_at DESC LIMIT 1) last_status FROM guests g ORDER BY created_at DESC").fetchall()
  sends=c.execute("SELECT s.*,g.name,g.phone FROM sends s JOIN guests g ON g.id=s.guest_id ORDER BY s.updated_at DESC LIMIT 150").fetchall()
 return render_template("index.html",guests=guests,sends=sends,template=cfg("template"),pdf_name=cfg("pdf_name"),live=live())
@app.post("/template")
def template():
 setcfg("template",request.form.get("template","")[:5000]);return redirect(url_for("home"))
@app.post("/pdf")
def pdf():
 f=request.files.get("pdf")
 if not f or not f.filename or Path(f.filename).suffix.lower()!=".pdf":return "Choose a PDF file.",400
 name=uuid.uuid4().hex+"_"+secure_filename(f.filename);f.save(UPLOADS/name);setcfg("pdf_name",name);return redirect(url_for("home"))
@app.post("/guest")
def add_guest():
 name=request.form.get("name","").strip()[:160]; number=phone(request.form.get("phone")); typ=request.form.get("invite_type","").strip()[:100]; opted=int(request.form.get("opted_in")=="on")
 if not name or len(number)<10:return "Enter a valid name and phone number.",400
 with con() as c:c.execute("INSERT INTO guests VALUES(?,?,?,?,?,?)",(uuid.uuid4().hex,name,number,typ,opted,now()))
 return redirect(url_for("home"))
@app.post("/import")
def import_file():
 f=request.files.get("file")
 if not f:return "Choose XLSX or CSV.",400
 if f.filename.lower().endswith(".xlsx"): rows=load_workbook(f.stream,read_only=True,data_only=True).active.iter_rows(values_only=True)
 elif f.filename.lower().endswith(".csv"): rows=csv.reader(io.StringIO(f.stream.read().decode("utf-8-sig")))
 else:return "Only XLSX and CSV supported.",400
 added=0; first=True
 with con() as c:
  for r in rows:
   if first:first=False;continue
   if len(r)<2 or not r[0] or not r[1]:continue
   num=phone(r[1])
   if len(num)<10:continue
   c.execute("INSERT INTO guests VALUES(?,?,?,?,?,?)",(uuid.uuid4().hex,str(r[0]).strip(),num,str(r[2] or "") if len(r)>2 else "",0,now()));added+=1
 return redirect(url_for("home"))
def queue_guest(gid):
 with con() as c:
  g=c.execute("SELECT * FROM guests WHERE id=?",(gid,)).fetchone()
  if not g or not g["opted_in"]:return False
  c.execute("INSERT INTO sends VALUES(?,?,?,?,?,?,?,?,?)",(uuid.uuid4().hex,gid,text_for(cfg("template"),g),cfg("pdf_name"),"queued",None,None,now(),now()))
 return True
@app.post("/queue/<gid>")
def queue_one(gid):
 if not queue_guest(gid):return "Guest missing or recipient opt-in not recorded.",400
 return redirect(url_for("home"))
@app.post("/queue-all")
def queue_all():
 with con() as c: ids=[r["id"] for r in c.execute("SELECT id FROM guests WHERE opted_in=1")]
 for gid in ids:queue_guest(gid)
 return redirect(url_for("home"))
@app.post("/queue/start")
def queue_start():
 if not live():return "Preview-only mode: configure Official WhatsApp Cloud API.",400
 stop.clear();start_worker();return redirect(url_for("home"))
@app.post("/queue/pause")
def queue_pause():
 stop.set()
 with con() as c:c.execute("UPDATE sends SET status='paused',updated_at=? WHERE status='queued'",(now(),))
 return redirect(url_for("home"))
@app.post("/webhook/status")
def webhook():
 # Production deployment must add Meta webhook challenge and signature verification.
 data=request.get_json(silent=True) or {};count=0
 with con() as c:
  for e in data.get("entry",[]):
   for ch in e.get("changes",[]):
    for s in ch.get("value",{}).get("statuses",[]):
     if s.get("id") and s.get("status"):c.execute("UPDATE sends SET status=?,updated_at=? WHERE provider_id=?",(s["status"],now(),s["id"]));count+=1
 return jsonify({"updated":count})
@app.get("/export.csv")
def export_csv():
 with con() as c: rows=c.execute("SELECT g.name,g.phone,g.invite_type,g.opted_in,s.status,s.provider_id,s.error,s.updated_at FROM guests g LEFT JOIN sends s ON s.guest_id=g.id ORDER BY g.created_at").fetchall()
 out=io.StringIO();w=csv.writer(out);w.writerow(["Name","Phone","Invite Type","Opted In","Status","Provider ID","Error","Updated At"])
 for r in rows:w.writerow(list(r))
 resp=make_response(out.getvalue());resp.headers["Content-Disposition"]="attachment; filename=mrg-report.csv";resp.headers["Content-Type"]="text/csv; charset=utf-8";return resp
@app.get("/health")
def health():return jsonify({"ok":True,"mode":"live" if live() else "preview_only"})
if __name__=="__main__":
 init_db()
 start_worker()
 host="127.0.0.1"
 port=int(os.getenv("APP_PORT","5000"))
 threading.Timer(1.2,lambda:webbrowser.open(f"http://{host}:{port}")).start()
 app.run(host=host,port=port,debug=False,use_reloader=False)
