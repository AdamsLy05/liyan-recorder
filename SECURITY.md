# Security policy

## Supported code

Security and privacy fixes target the current `main` branch. Archived build packages are historical evidence and are not maintained artifacts.

## Report privately

Do not post real records, screenshots with personal identifiers, keys or exploit details in a public issue. Use GitHub private vulnerability reporting for this repository.

Potential security issues include unintended network upload, backup export containing credentials, unsafe import paths, key disclosure, permission bypasses and data-loss bugs in scan reconciliation.

## Privacy invariants

- Record data stays on the device unless the user explicitly exports or sends it.
- A denied, partial or interrupted media scan must not be interpreted as deletion.
- Backup and export must not include API keys, signing material or unrelated files.
- Only original photos may be changed, and destructive actions must have a visible confirmation path.
- Screenshots published with the project must not expose a real name, account, phone number or private content.
