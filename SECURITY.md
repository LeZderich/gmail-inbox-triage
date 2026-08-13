# Security policy

## What this project touches

This tool reads a Gmail inbox and can move messages to Trash and apply labels. OAuth tokens (`token.json`) and the Desktop client secret (`credentials.json`) grant **modify** access to that mailbox.

## Do not

- Open an issue that includes `token.json`, `credentials.json`, `.env`, or a real checkpoint from a production mailbox.
- Commit those files. They are gitignored.
- Paste message bodies, sender addresses, or other personal mail content into public issues unless you have stripped them.

## Reporting a vulnerability

Contact the repository owner privately (GitHub security advisory or private message).
Do not file a public GitHub issue for a token leak or an auth bypass.

If you accidentally committed a token, revoke it in [Google Account permissions](https://myaccount.google.com/permissions) and treat the client secret as compromised.
