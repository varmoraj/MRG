# MRG — Online WhatsApp Invitation Manager

MRG is being developed as a browser-based web application. Users will open a secure website on a phone or computer; no Python, command prompt, desktop installation or local software setup is required for end users.

## Planned workflow
1. Sign in to the online MRG workspace.
2. Import guest list from Excel/CSV or add guests manually.
3. Upload the invitation PDF.
4. Edit and preview the personalised message.
5. Review recipient consent and the send list.
6. Queue approved WhatsApp messages and monitor delivery status.
7. Export the final report.

## Architecture
- Browser frontend
- Secure hosted backend
- Persistent database and private PDF storage
- Official WhatsApp Business Platform integration
- Background sending queue and delivery status webhook

GitHub Pages alone cannot run the secure backend or WhatsApp sender. A hosted backend and persistent storage are required. Hosting and WhatsApp provider charges must be checked before production; the project will target a ₹0 prototype where practical.

## WhatsApp compliance
Send only to recipients with recorded opt-in, use approved templates where required, and follow Meta's current policy, quality and throughput limits. Random delays do not guarantee an account will avoid restrictions. Pause sending on provider throttling or quality warnings.

## Privacy
Never commit access tokens, guest contact lists, invitation PDFs, database files or private exports to GitHub. Secrets and customer data must stay in protected server-side storage.
