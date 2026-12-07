# Mailcow IdP provision (Keycloak km0digital)

Idempotent operator script: create Mailcow domain + mailbox (if missing), wire Keycloak user for SSO.

## Script

- Path: `/opt/km0-mail/scripts/km0-mailcow-idp-provision.py`
- Runs on **amvara10** (Mailcow API on `127.0.0.1:8880`, MariaDB via php-fpm container).
- Does **not** publish public DNS (MX / DKIM). Operator must point DNS for inbound mail.

## What it does

1. Ensure Mailcow **domain** exists (API `add/domain`).
2. Ensure Mailcow **mailbox** exists (API `add/mailbox`); generated local password is **not printed** (optional `--password-file`).
3. Ensure Keycloak user in realm `km0digital` (create if missing).
4. Set user attribute `mailcow_password` from the mailbox password hash (User Profile unmanaged attrs: `ADMIN_EDIT`).
5. Assign realm role `km0MailUser`.
6. Set `mailbox.authsource = keycloak` and clear IdP access_token cache.

## Env (Keycloak)

Required on the shell that runs the script:

```bash
export KEYCLOAK_URL=https://sso.km0digital.com
export KEYCLOAK_ADMIN=...          # master realm admin
export KEYCLOAK_ADMIN_PASSWORD=...
```

Never put these values in Discord, git, or wiki bodies.

## Usage

```bash
ssh amvara10
cd /opt/km0-mail
# dry-run
python3 scripts/km0-mailcow-idp-provision.py --dry-run user@mail.example.com
# live
python3 scripts/km0-mailcow-idp-provision.py user@mail.example.com
# optional quota (MiB) and secure password file for new mailboxes
python3 scripts/km0-mailcow-idp-provision.py user@mail.example.com --quota 3072 \
  --password-file /root/secrets/mailcow-mailbox-user@mail.example.com.pass
```

Re-run is safe: existing domain/mailbox/user are updated (hash re-wired, role ensured, `authsource=keycloak`).

## BYOD checklist

| Step | Owner |
|------|--------|
| Keycloak account (email = mailbox) | User / operator |
| Mailcow domain + mailbox + IdP wire | This script |
| DNS MX / DKIM for the domain | Operator (cdmon / registrar) |
| SSO login test | https://mail.km0digital.com/ → Keycloak |

Keycloak alone is **not** enough when `login_provisioning=0`: Mailcow must already have the domain and mailbox.

## Go-live example (2026-12-03)

- Domain: `mail.econsultants.es` (parent `econsultants.es` stays on Microsoft 365).
- Mailbox: `info@mail.econsultants.es` (Keycloak SSO).
- DNS on CDMON AMVARA (`cdmon-2`): A/MX/SPF/DKIM/DMARC on host `mail` / `*.mail` only.
- Confirmed: SSO, external inbound to KM0, apex Microsoft inbound unchanged; customer notified.
- Redmine: #8480 · wiki `KM0_Mailcow`.

## Related

- Wiki: Redmine `KM0_Mailcow` (amvara-general)
- Ticket: #8480
- Live Mailcow: `/opt/mailcow-dockerized`
- SSO client: `km0-mail-web` (realm `km0digital` on amvara3)


## Mailcow password vs Keycloak SSO password

Browser login at `mail.km0digital.com` uses **Keycloak** (Authorization Code). IMAP/SMTP use the Keycloak user attribute `mailcow_password` (Mailcow `mailpassword_flow=1`).

Always provision with this script (not raw `add/mailbox` alone):

1. Mailcow mailbox + domain
2. Keycloak user + `mailcow_password` hash + role `km0MailUser`
3. `mailbox.authsource = keycloak`
4. Keycloak SSO password (`--password-file`) so the SSO form accepts the same secret

**Do not** create mailboxes only in Mailcow UI/API with `authsource=mailcow` when `force_sso=1` — users cannot sign in at Keycloak.

`--password-file` briefly sets `authsource=mailcow` so Mailcow accepts the password hash update, then re-wires Keycloak.

### Example (existing mailbox → IdP)

```bash
export KEYCLOAK_URL=https://sso.km0digital.com
export KEYCLOAK_ADMIN=...
export KEYCLOAK_ADMIN_PASSWORD=...
printf '%s
' 'SECRET' > /root/secrets/user.pass && chmod 600 /root/secrets/user.pass
python3 scripts/km0-mailcow-idp-provision.py user@example.com --password-file /root/secrets/user.pass
```
