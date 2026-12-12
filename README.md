# MRG WhatsApp Invitation Sender

Windows 11 local-first tool for Excel/CSV guest import, personalised invitations, PDF attachments, opt-in tracking, send queue and CSV reports.

## Run locally
Install Python 3.11+. In Command Prompt:

```bat
py -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
copy .env.example .env
py app.py
```
Open http://127.0.0.1:5000. Default mode is preview-only.

## Official WhatsApp sending
Requires a WhatsApp Business Platform account, an approved template with a document header, documented recipient opt-in, and local `.env` values for WHATSAPP_ACCESS_TOKEN, WHATSAPP_PHONE_NUMBER_ID, WHATSAPP_TEMPLATE_NAME and WHATSAPP_ENABLED=true. Never commit credentials, recipient lists, PDFs or database files. Queue pacing is not a way to bypass limits; sending pauses on throttling/provider quality errors.
