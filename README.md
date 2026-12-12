# MRG — Invitation Studio

A browser-first invitation workspace. No login, Python installation, command prompt or desktop application is required to use the frontend prototype.

## Publish the website
The static website files are in the repository root: index.html, styles.css and app.js. Enable GitHub Pages for the main branch and root folder in repository Settings → Pages to publish it.

## Prototype features
- Responsive mobile and desktop interface
- Import guest lists from Excel (.xlsx/.xls) or CSV
- Add and remove guests manually
- Record recipient opt-in (off by default for imported contacts)
- Upload and locally preview a PDF invitation
- Personalised message template with {{NAME}} and {{INVITATION_TYPE}}
- Preview and export guest list as CSV

## WhatsApp sending is not connected yet
This frontend is a preparation/preview prototype. It does not send WhatsApp messages, and the Send button is intentionally disabled. Real sending requires a deployed secure backend, private file storage, a persistent database, Official WhatsApp Business Platform credentials and approved message templates as applicable. Never put WhatsApp access tokens in browser JavaScript or GitHub.

GitHub Pages hosts the static frontend only; it cannot run the existing Flask backend or a background sending queue. Before production, add server-side abuse protection, verified webhooks, consent records, queue controls, provider status handling and data retention controls. The no-login user experience can remain, but a public sender needs abuse prevention and isolated guest data.

## WhatsApp compliance
Send only to recipients with recorded opt-in, use approved templates where required, and follow Meta's current policy, quality and throughput limits. Random delays do not guarantee an account will avoid restrictions. Pause sending on provider throttling or quality warnings.

## Privacy
This static prototype keeps the guest list in page memory only; it is not saved to a cloud database. The selected PDF is previewed locally in the browser. Do not commit guest lists, invitation PDFs, database files, exports or credentials to this repository.
