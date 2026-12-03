#!/usr/bin/env python3
"""Provision Mailcow domain + mailbox and wire Keycloak IdP (km0digital).

Creates (idempotent):
  1. Mailcow domain (if missing)
  2. Mailcow mailbox (if missing)
  3. Keycloak user (if missing)
  4. Keycloak attribute mailcow_password from mailbox hash
  5. Realm role km0MailUser
  6. mailbox.authsource = keycloak

Does NOT configure public DNS (MX/DKIM). Operator must point DNS for inbound mail.

Env (required for Keycloak steps):
  KEYCLOAK_URL              e.g. https://sso.km0digital.com
  KEYCLOAK_ADMIN            master realm admin user
  KEYCLOAK_ADMIN_PASSWORD

Mailcow API:
  Reads /opt/mailcow-dockerized/mailcow.conf (API_KEY, DB*)
  Calls http://127.0.0.1:8880

Usage:
  python3 km0-mailcow-idp-provision.py user@example.com
  python3 km0-mailcow-idp-provision.py user@example.com --dry-run
  python3 km0-mailcow-idp-provision.py user@example.com --quota 3072
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import string
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

MAILCOW_CONF = Path("/opt/mailcow-dockerized/mailcow.conf")
MAILCOW_API = "http://127.0.0.1:8880"
REALM = "km0digital"


def load_mailcow_conf() -> dict:
    env = {}
    for line in MAILCOW_CONF.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k] = v.strip().strip('"').strip("'")
    return env


def mailcow_api(method: str, path: str, payload: dict | None = None):
    conf = load_mailcow_conf()
    key = conf.get("API_KEY")
    if not key:
        raise SystemExit("API_KEY missing in mailcow.conf")
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        MAILCOW_API + path,
        data=data,
        method=method,
        headers={"X-API-Key": key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read().decode()
            return r.status, (json.loads(body) if body else None)
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            parsed = json.loads(body) if body else body
        except json.JSONDecodeError:
            parsed = body
        return e.code, parsed


def sql(q: str) -> str:
    conf = load_mailcow_conf()
    r = subprocess.run(
        [
            "docker",
            "exec",
            "-i",
            "mailcowdockerized-php-fpm-mailcow-1",
            "mariadb",
            "--skip-ssl",
            "-u" + conf["DBUSER"],
            "-p" + conf["DBPASS"],
            "mailcow",
            "-N",
            "-e",
            q,
        ],
        capture_output=True,
        text=True,
    )
    if r.returncode:
        raise SystemExit(r.stderr)
    return r.stdout.strip()


def gen_password(n: int = 24) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(n))


def kc_token(base: str, user: str, password: str) -> str:
    body = urllib.parse.urlencode(
        {
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": user,
            "password": password,
        }
    ).encode()
    req = urllib.request.Request(
        base.rstrip("/") + "/realms/master/protocol/openid-connect/token",
        data=body,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["access_token"]


def kc_json(base: str, token: str, method: str, path: str, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        base.rstrip("/") + path,
        data=data,
        method=method,
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:500]


def ensure_domain(domain: str, dry: bool) -> str:
    code, data = mailcow_api("GET", f"/api/v1/get/domain/{domain}")
    if isinstance(data, dict) and data.get("domain_name") == domain:
        return "exists"
    if isinstance(data, list) and data and data[0].get("domain_name") == domain:
        return "exists"
    if dry:
        return "would_create"
    payload = {
        "domain": domain,
        "description": f"KM0 IdP provision {domain}",
        "aliases": "100",
        "mailboxes": "100",
        "defquota": "3072",
        "maxquota": "10240",
        "quota": "102400",
        "active": "1",
        "restart_sogo": "1",
    }
    code, res = mailcow_api("POST", "/api/v1/add/domain", payload)
    if code not in (200, 201):
        raise SystemExit(f"add/domain failed {code}: {res}")
    # confirm
    code, data = mailcow_api("GET", f"/api/v1/get/domain/{domain}")
    ok = (isinstance(data, dict) and data.get("domain_name") == domain) or (
        isinstance(data, list) and data and data[0].get("domain_name") == domain
    )
    if not ok:
        raise SystemExit(f"domain not visible after create: {data}")
    return "created"


def ensure_mailbox(email: str, local: str, domain: str, quota: int, dry: bool) -> tuple[str, str | None]:
    code, data = mailcow_api("GET", f"/api/v1/get/mailbox/{email}")
    exists = False
    if isinstance(data, list) and data and data[0].get("username") == email:
        exists = True
    elif isinstance(data, dict) and data.get("username") == email:
        exists = True
    if exists:
        return "exists", None
    if dry:
        return "would_create", None
    plain = gen_password()
    payload = {
        "local_part": local,
        "domain": domain,
        "name": local,
        "quota": str(quota),
        "password": plain,
        "password2": plain,
        "active": "1",
        "force_pw_update": "0",
        "tls_enforce_in": "0",
        "tls_enforce_out": "0",
        "sogo_access": "1",
        "imap_access": "1",
        "pop3_access": "0",
        "smtp_access": "1",
        "sieve_access": "1",
    }
    code, res = mailcow_api("POST", "/api/v1/add/mailbox", payload)
    if code not in (200, 201):
        raise SystemExit(f"add/mailbox failed {code}: {res}")
    return "created", plain


def wire_keycloak(email: str, dry: bool) -> dict:
    base = os.environ.get("KEYCLOAK_URL", "").rstrip("/")
    user = os.environ.get("KEYCLOAK_ADMIN", "")
    pw = os.environ.get("KEYCLOAK_ADMIN_PASSWORD", "")
    if not base or not user or not pw:
        raise SystemExit(
            "KEYCLOAK_URL / KEYCLOAK_ADMIN / KEYCLOAK_ADMIN_PASSWORD required"
        )
    if dry:
        return {"user": "would_wire"}

    token = kc_token(base, user, pw)
    # ensure unmanaged attrs
    code, profile = kc_json(base, token, "GET", f"/admin/realms/{REALM}/users/profile")
    if code == 200 and isinstance(profile, dict):
        if profile.get("unmanagedAttributePolicy") != "ADMIN_EDIT":
            profile["unmanagedAttributePolicy"] = "ADMIN_EDIT"
            kc_json(base, token, "PUT", f"/admin/realms/{REALM}/users/profile", profile)

    code, users = kc_json(
        base,
        token,
        "GET",
        f"/admin/realms/{REALM}/users?email="
        + urllib.parse.quote(email)
        + "&exact=true",
    )
    if code != 200:
        raise SystemExit(f"KC list users failed {code}: {users}")
    users = [u for u in (users or []) if (u.get("email") or "").lower() == email.lower()]
    created_user = False
    if not users:
        local = email.split("@", 1)[0]
        payload = {
            "username": email,
            "email": email,
            "enabled": True,
            "emailVerified": True,
            "firstName": local,
            "lastName": email.split("@", 1)[1],
        }
        code, _ = kc_json(base, token, "POST", f"/admin/realms/{REALM}/users", payload)
        if code not in (201, 204):
            raise SystemExit(f"KC create user failed {code}")
        created_user = True
        code, users = kc_json(
            base,
            token,
            "GET",
            f"/admin/realms/{REALM}/users?email="
            + urllib.parse.quote(email)
            + "&exact=true",
        )
        users = [
            u for u in (users or []) if (u.get("email") or "").lower() == email.lower()
        ]
    if len(users) != 1:
        raise SystemExit(f"KC users for {email}: {len(users)}")
    uid = users[0]["id"]

    hashv = sql(f"SELECT password FROM mailbox WHERE username='{email}'")
    if not hashv:
        raise SystemExit("mailbox hash missing")

    code, u = kc_json(base, token, "GET", f"/admin/realms/{REALM}/users/{uid}")
    attrs = u.get("attributes") or {}
    attrs["mailcow_password"] = [hashv]
    u["attributes"] = attrs
    u["enabled"] = True
    u["emailVerified"] = True
    code, _ = kc_json(base, token, "PUT", f"/admin/realms/{REALM}/users/{uid}", u)
    if code not in (204, 200):
        raise SystemExit(f"KC user PUT failed {code}")

    code, role = kc_json(base, token, "GET", f"/admin/realms/{REALM}/roles/km0MailUser")
    if code == 200:
        kc_json(
            base,
            token,
            "POST",
            f"/admin/realms/{REALM}/users/{uid}/role-mappings/realm",
            [role],
        )

    sql(f"UPDATE mailbox SET authsource='keycloak' WHERE username='{email}'")
    sql("UPDATE identity_provider SET value='' WHERE `key`='access_token'")
    auth = sql(f"SELECT authsource FROM mailbox WHERE username='{email}'")
    role_ok = code == 200
    return {
        "user_id": uid,
        "created_user": created_user,
        "authsource": auth,
        "mailcow_password": True,
        "km0MailUser_role": role_ok,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("email")
    ap.add_argument("--quota", type=int, default=3072, help="Mailbox quota MiB")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "--password-file",
        help="If a new mailbox password is generated, write it here (chmod 600). Never printed.",
    )
    args = ap.parse_args()
    email = args.email.strip().lower()
    if "@" not in email:
        raise SystemExit("email must contain @")
    local, domain = email.split("@", 1)

    print(f"email={email} domain={domain} dry_run={args.dry_run}")
    dstat = ensure_domain(domain, args.dry_run)
    print(f"domain: {dstat}")
    mstat, mpass = ensure_mailbox(email, local, domain, args.quota, args.dry_run)
    print(f"mailbox: {mstat}")
    if mpass:
        # Local mailbox password is only used to seed the hash for IdP (mailcow_password).
        # Never print it (Discord / logs). Optional secure file for operator recovery.
        if args.password_file and not args.dry_run:
            p = Path(args.password_file)
            p.write_text(mpass + "\n", encoding="utf-8")
            os.chmod(p, 0o600)
            print(f"mailbox_password_generated: written_to={p}")
        else:
            print("mailbox_password_generated: yes (not shown; hash wired to Keycloak)")
    kc = wire_keycloak(email, args.dry_run)
    print(f"keycloak: {json.dumps(kc)}")
    print("OK")


if __name__ == "__main__":
    main()
