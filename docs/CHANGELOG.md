## 2026-12-03

- IdP BYOD provision: `scripts/km0-mailcow-idp-provision.py` creates Mailcow domain+mailbox (idempotent), wires Keycloak `mailcow_password` + `km0MailUser`, sets `authsource=keycloak`. Docs: `docs/mailcow-idp-provision.md` (go-live example for `mail.econsultants.es` / `info@mail.econsultants.es`: DNS on CDMON, SSO + inbound confirmed; Redmine #8480).

## 2026-11-18

- Mailcow login dark contrast: harden `theme/dark.css` + `0081-custom-mailcow.css` (`html:has(#dark-mode-theme)` safety net) so login card, FIDO2, `.text-secondary`, and helper links stay readable in dark mode (`docs/mailcow-branding.md`).
- SOGo KM0 dark theme contrast: rebuild `custom-theme.js` so SOGo `md-colors` ink shades (500/600/700) stay light on dark surfaces, darken list toolbar accent, and inject contrast CSS via `custom-sogo.js`; re-apply with `scripts/apply-mailcow-branding.sh` (`docs/mailcow-branding.md`).
- Mailcow UI + SOGo KM0 branding: theme `km0` (Paper/Snow/Mist/Ink/Signal), Redis UI texts/logos, SOGo `custom-theme.js` + logos; pack in `config/mailcow-branding/`; re-apply via `scripts/apply-mailcow-branding.sh` after Mailcow `./update.sh` (`docs/mailcow-branding.md`). SSO `/sogo-auth` unchanged.

## 2026-10-25

- Roundcube local image `1.7.4-php8.4.27` → `1.7.5-php8.4.27` (Sunday stack update; security release; rebuild via `docker/roundcube-php8427`; backup `/var/backups/km0-mail/20261025-170430` + Roundcube DB dump). KM0 plugin/skin binds unchanged.
- Rspamd `4.2.2` → `4.2.3` (Sunday stack update; phishtank default off / RBL merge behavioural; no KM0 `local.d` syntax migration).

## 2026-10-04

- Rspamd `4.2.0` → `4.2.1` (Sunday stack update; security/bugfix patch; backup `/var/backups/km0-mail/20261004-170046`). No config-syntax migration; `local.d` and `rspamd-data` kept.

## 2026-09-07

- Roundcube `1.7.3-apache` → `1.7.4-apache` (Sunday stack update; maildir+DB backed up under `/var/backups/km0-mail/20260907-182623`; KM0 plugin binds unchanged).

# Changelog

## [Unreleased]

### Added

- Host nginx social link preview: crawlers (Discord/Slack/WhatsApp/…) get `social-preview.html` with Open Graph/Twitter tags and `/brand/og-preview.png` instead of following Mailcow OIDC → Keycloak (no card meta). Assets in `nginx/html/` + `config/mailcow-branding/assets/`; restored by `scripts/mailcow-post-update.sh` (`config/mailcow-branding/README.md`).
- IdP provision: optional `--password-file` syncs Mailcow mailbox hash + Keycloak SSO login password (existing mailboxes need this for browser SSO; `mailcow_password` attr alone covers IMAP/SMTP) in `scripts/km0-mailcow-idp-provision.py`.
- Docs: IdP provision go-live example for `mail.econsultants.es` / `info@mail.econsultants.es` (CDMON DNS, SSO + inbound confirmed; Redmine #8480) in `docs/mailcow-idp-provision.md`.

### Fixed

- Mailcow branding re-apply: `scripts/apply-mailcow-branding.sh` also installs `custom-sogo.js` / `theme.js` into the `sogo-web` Docker volume (`WebServerResources/js`) that nginx serves, and asserts form-based `mc_logout` is present (`docs/mailcow-branding.md`).
- SOGo logout: replace `fetch()` POST in `custom-sogo.js` `mc_logout()` with a form submit so Mailcow can complete the browser redirect chain through Keycloak `end_session` (fetch cannot follow that cross-origin flow).
- autoagents: stop committing noop `VERSION` / 001 reviewer stamp every loop cycle; bump VERSION only when a new FEAT is created; stamp-only dirty trees are skipped (VERSION restored to HEAD).

### Changed

- Rspamd image `4.2.0` → `4.2.1`. Recreated only the rspamd container; mail volumes untouched. Upstream 4.2.1 is security/HTTP/Redis/maps/DKIM fixes with no config-syntax migration.
- Roundcube image `1.6.18-apache` → `1.7.3-apache`. Dedicated cutover: DocumentRoot stays `public_html`; assets served via `public_html/static.php` (no `public_html/{skins,plugins}` symlinks). km0 bind-mounts remain `/var/www/html/skins/km0` and `/var/www/html/plugins/km0_*`. Schema auto-migrated (`2022100100`, `2025092300`). `km0_sso_provision` `oauth_login` hook still present (OAuth remains disabled). Maildir + mail DB untouched; Roundcube DB dumped under `/var/backups/km0-mail/roundcube-pre-1.7-*` before recreate.
- Rspamd image `3.8` → `4.1.5`. Mail volumes left running; only the rspamd container was recreated. KM0 `local.d` (milter proxy, DKIM, milter_headers) loaded without a config-syntax migration.
- Clearer login errors: the km0 skin (`skins/km0/js/i18n.js`) now rewrites Roundcube's generic `"Login failed."` / `"Server Error!"` toast into a specific, localized (EN/ES/CA/DE) sticky message — "Incorrect email or password…" for auth failures vs. "The mail server is temporarily unavailable…" for connection/storage errors — so users know exactly what went wrong. Implemented by synchronously wrapping `rcmail.display_message` before Roundcube flushes its queued login message (no core changes)
- Single Proton-style login (password-only): `mail.km0digital.com/` now serves the native Roundcube login form directly (proxied, no redirect — a 302 broke the login POST since Roundcube posts the form to `/?_task=login`); the legacy `/login.html` `302`-redirects to `/index.php?_task=login` and the static branded landing is retired. OAuth is disabled in `config/roundcube/config.inc.php` (`oauth_provider = null`) so the "Login with KM0 Mail" button and the Dex redirect loop are gone (the `km0_sso_provision` plugin stays dormant — its `oauth_login` hook never fires). The skin login page (`skins/km0/templates/login.html` + `i18n.js`) drops the `auth.km0digital.com` "Other sign-in options"/hardcoded register links and the Google/activate banners; its only secondary link is a local "Create a free account" → `/register`, and a `registered=1` banner confirms signup. `/register` is simplified to username + password → `username@km0digital.com` (custom-domain selector + contact field removed; adding more addresses/domains is a post-login phase 2). Runbook URL table + auth-tracks updated
- Native-first login is now canonical (Redmine #7605): nginx serves the branded `/login.html` and `/register` locally instead of `302`-redirecting to `auth.km0digital.com`; login page leads with email + password and demotes OpenCloud / LDAP SSO to an "Other ways to sign in" section; register banner clarifies verification is required before sending. Hub / Dex SSO is now optional/legacy. Docs + `verify-mail-stack` updated to expect native login
- Docs + smoke script aligned to native-first login (Redmine #7605): `docs/runbook.md` URL table and auth-tracks now document native password login at `/` (HTTP 200 branded page) as canonical and mark Auth Hub / Dex SSO and the km0-opencloud register-api (:8091) as optional/legacy; `docs/opencloud-registration-integration.md` and `README.md` clarify the self-contained `/api/register` (:8092) happy path; `scripts/verify-mail-stack.sh` now expects the native login page (200 text/html, no hub `302`) at `/` and probes public `/api/register` (400 on empty body) instead of asserting a `login.html` hub redirect
- Autoagents Redmine time tracking: refresh `YYYYMMDD-HHMM` stamp on FEAT/NEW → WIP so duration starts when work begins (not when the task was queued); `redmine_sync.py` parses WIP stamps and Markdown `**Closed at (UTC):**` lines
- Autoagents Redmine sync: stop posting `time_entry` / spent hours; keep *Time taken* in the closing note only (informational). Drop `REDMINE_ACTIVITY_ID`; omit duration when `Closed at (UTC)` is missing instead of inventing end times

### Fixed

- Autoagents Redmine duration label: skip *Time taken* when `Closed at (UTC)` is missing instead of falling back to `datetime.now()` (avoids inflated durations)

### Added

- Self-service custom domains (Phase 2): new `km0_domains` Roundcube plugin adds a **Settings → My domains** section where any authenticated user adds a domain, publishes DNS, verifies it, and creates/manages multiple addresses on it (`user@customdomain`). Backed by new owner-scoped, Bearer-protected `mail-provision-api` endpoints (`/my/domains`, `/my/addresses` with GET/POST/DELETE) and the existing `domain-verify-api` status/check; the plugin calls both server-to-server so no token reaches the browser. Ownership tracked by `mail_domains.owner_email` (`sql/init/06-domain-owner-email.sql`; `/register` custom now sets it). Operators use the same UI (an operator is just a user)
- Self-contained public registration (Redmine #7605): `mail-provision-api` now exposes a public `POST /register` (per-IP rate-limited, freemail-rejected, never IDM-linked) that reuses `provision_mailbox`; nginx `/api/register` proxies to `:8092` instead of the cross-repo km0-opencloud register-api (`:8091`). Custom-mode signups get a `continue_to` to the domain DNS wizard
- Custom domain (Model B) outbound DKIM signing (Redmine #7605): `mail_domains.dkim_private_key` migration (`sql/init/05-custom-domain-dkim.sql`); `domain-verify-api` now persists **both** DKIM keys on first generation, generates them on the wizard's first `/status` view (so the DKIM record is shown), and on verification materializes the domain's private key to `/var/lib/rspamd/dkim/<domain>.<selector>.key` (`_rspamd`-owned, `0600`) + SIGHUP-reloads Rspamd so it signs `d=<customdomain>` via the generic `$domain.$selector.key` map — no per-domain config. `/check` is now usable by the public DNS wizard (per-IP rate-limited; a supplied Bearer token must still be valid). Inbound already flowed from `active=true` via Postfix hash maps. Private key lives in the trusted DB and re-materializes on volume loss. Runbook: end-to-end custom-domain onboarding
- SPIKE #12 closed as **wontfix**: Google IdP will not map directly into Roundcube (`docs/spike-google-idp-roundcube-mailbox-map.md`); keep Dex LDAP OAuth + password; Roundcube discards `oauth_login` username rewrite and Dovecot `username_attribute=email` requires token email = mailbox
- Post-activate verify happy path (issue #15): Roundcube login `?activated=1` banner; `entry` next_steps (password → verify → optional LDAP); wizard/hub copy stresses mailbox password + inbox verify (no Google IdP for mail); runbook checklist
- Hub SSO cookie + Google-safe continue (issue #14, supersedes #11): Auth Hub `sso=all` on cloud bridge for unified/`service=mail`; `/sso-continue` chooser (LDAP OAuth / activate-mail.html / password) — no auto `prompt=none`; login `service=mail` activate CTA (cross-repo `/opt/km0-auth/host-www/`)
- Activate Mail API (issue #10): `POST /activate` (local_part + opencloud_uuid + contact_email + password → `foo@km0digital.com`), `POST /link`, lookup `activate_required` soft-fail; freemail never a mailbox; docs clarify Google = Cloud IdP, Roundcube = password + Dex LDAP OAuth
- One mailbox per OpenCloud user (issue #13): unique partial index on `mail_accounts.opencloud_uuid`, index on `contact_email`; `mail-provision-api` returns existing or `409 uuid_already_linked` on duplicate uuid; `GET /lookup/by-uuid/` and `/lookup/by-contact/` helpers
- Docs: agent pipeline order for mail SSO / activate (`docs/agent-pipeline-mail-activate.md`) so FEATs #10–#15 and opencloud #23–#26 do not race (issue #16)
- Agent 001 dedupe (issue #16 follow-up): `issue_checker_agent.py` skips when `WIP|UNTESTED|TESTING|CLOSED-<N>-*` exists or issue has `agent:wip|untested|testing` (stops recreating FEATs after rename)

### Fixed

- Dovecot OAuth/XOAUTH2 for Roundcube Dex LDAP SSO (issue #9): image upgraded to Dovecot CE 2.4 with built-in oauth2; IMAP advertises `AUTH=XOAUTH2` when `DOVECOT_OAUTH_CLIENT_SECRET` is set (ends silent OAuth→login-form loop caused by missing driver on Bookworm 2.3)
- Roundcube KM0 login: `i18n.js` script uses skin-relative `/js/i18n.js` so Roundcube no longer doubles the path to `skins/km0/skins/km0/js/i18n.js` (issue #8)

### Changed

- Dovecot: CE 2.4 config (`mail_driver`/`mail_path`, inline SQL passdb/userdb, `auth-local.conf` rendered at start)

### Changed

- Mail auth + Roundcube login: civic dark KM0 tokens (Paper/Snow/Mist/Ink/Signal), IBM Plex / Bricolage, and canonical K0 favicon/logo (replacing Inter + purple gradient)
- Nginx: `/`, `/login.html`, and `/register` redirect to Auth Hub (`auth.km0digital.com`); Roundcube login links point at the hub
- Roundcube OAuth: Dex auth/token URIs and LDAP `connector_id` for OpenCloud SSO
- verify-mail-stack: expect `/login.html` redirect to Auth Hub

### Added

- Branded login landing: mailbox password primary, OpenCloud / LDAP secondary with redirect hint (en/es/ca/de)
- Registration: password confirmation field, client-side validation, and localized API error messages
- Roundcube login skin: links to self-registration and branded landing (`/login.html`)

### Fixed

- Nginx: `/` redirects to `/login.html`; Roundcube task URLs with query args still route to `/index.php`
- Branded auth pages: register submit button alignment; OpenCloud / LDAP wording (replacing generic “KM0 LDAP”)
- Dovecot auth: OAuth2 passdb enabled only when driver and `DOVECOT_OAUTH_CLIENT_SECRET` are present (fixes *Auth process broken* on Debian Bookworm)
- mail-provision-api: STARTTLS on SMTP submission for verification emails
- verify-mail-stack: Dovecot auth worker and Postfix sender-verification checks
- Postfix submission: `smtpd_tls_security_level=may` on port 587 (fixes hung banner with `encrypt`)

### Added

- Public mail registration (issue #6): Model A (`@km0digital.com`) and Model B (custom domain DNS wizard)
- `mail-provision-api` and `domain-verify-api` services; SQL migration `03-registration-schema.sql`
- Branded auth pages at `host-www/mail-auth/` (`/login.html`, `/register`, `/domain.html`, `/verify`)
- Dex LDAP OAuth (no Google): Roundcube OAuth2, Dovecot XOAUTH2, `km0_sso_provision` plugin
- Pre-verification outbound hold via Postfix sender policy; Roundcube `km0_verification_banner` plugin
- Same-origin nginx proxy for `/api/register` and mail APIs; docs in `opencloud-registration-integration.md`

### Added (prior)

- Roundcube KM0 login branding: custom `km0` skin (extends Elastic) with logo, favicon, and styled login page
- KM0 login page language switch (CA/ES/EN/DE) with client-side i18n (`skins/km0/js/i18n.js`); browser/query/localStorage locale detection

### Fixed

- KM0 login form: hide Elastic `input-group-prepend` icons so username/password fields match OpenCloud-style plain inputs

### Changed

- Roundcube default locale set to `en_US` in `config/roundcube/config.inc.php`
- Runbook: Dovecot image rebuild steps after SSO revert; login skin file list includes `i18n.js`

### Reverted (2026-06-16)

- Rolled back experimental webmail SSO (issue #3): external `/login.html` wrapper, Roundcube OAuth, Dovecot XOAUTH2, `mail-provision-api`, and register proxy. Nginx restored to direct Roundcube proxy. SSO redesign deferred — see `docs/github-issue-mail-sso.md`.

### Changed

- Nginx vhost: polished TLS proxy to Roundcube (`127.0.0.1:8080`) with security headers; no auth-page redirect layer
- Runbook: OpenCloud SMTP example uses `host.docker.internal` (not `127.0.0.1`), current `SMTP_*` env var names, and `extra_hosts: host.docker.internal:host-gateway` for Docker relay to km0-mail on the host

### Deployed (server 2026-06-14)

- Nginx vhost + Let's Encrypt TLS for `https://mail.km0digital.com` (Roundcube via `127.0.0.1:8080`)
- UFW: ports 25, 587, 993 open
- DKIM key generated in Rspamd; DNS checklist: `docs/joker-dns-checklist.md`
- Fail2ban jail `km0-mail.local` installed on host

### Fixed

- Postfix recipient validation: rebuild hash maps from PostgreSQL at startup (`docker/postfix/build-hash-maps.sh`) instead of live `pgsql:` lookups that returned 451 tempfail under smtpd
- Postfix LMTP delivery: IPv4-only transport, chroot DNS (`resolv.conf` in queue dir), LMTP/smtpd chroot disabled
- Dovecot LMTP: SQL config path (`/run/dovecot/dovecot-sql.conf.ext`), absolute `home` in user_query
- Provisioning: create Maildir `cur/new/tmp`, reload Postfix maps after mailbox/alias changes

### Added

- Docker Compose stack: Postfix, Dovecot, Rspamd, Roundcube, PostgreSQL (`docker-compose.yml`)
- PostgreSQL schema: `mail_accounts`, `mail_aliases`, `mail_domains` with nullable `opencloud_uuid`
- Service configs under `config/postfix/`, `config/dovecot/`, `config/rspamd/`, `config/roundcube/`
- Nginx vhost template for `https://mail.km0digital.com` (`nginx/sites-available/mail`)
- Provisioning CLI: `scripts/km0-mail-admin` (mailbox, alias, list, set-password)
- Ops scripts: `scripts/backup-maildir.sh`, `scripts/verify-mail-stack.sh`, `scripts/setup-dkim.sh`
- Operations runbook: `docs/runbook.md`
- DNS operator checklist: `docs/joker-dns-checklist.md`
- Fail2ban jail template: `config/fail2ban/jail.d/km0-mail.local`
- Secrets template: `.env.example`

- 2026-09-21: bump rspamd 4.1.5 → 4.2.0 (Sunday catch-up; backup /var/backups/km0-mail/20260921-021717).
