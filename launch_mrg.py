import threading
import webbrowser
from app import app, init_db, start_worker

if __name__ == "__main__":
    init_db()
    start_worker()
    host = "127.0.0.1"
    port = 5000
    threading.Timer(1.5, lambda: webbrowser.open(f"http://{host}:{port}")).start()
    app.run(host=host, port=port, debug=False, use_reloader=False)
