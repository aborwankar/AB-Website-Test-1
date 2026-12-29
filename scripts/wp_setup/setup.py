#!/usr/bin/env python3
"""
Sets up a new WordPress on the shared cPanel account through its API (no SSH), for a domain
whose DNS is hosted elsewhere. Creates only new things: refuses if the folder already holds WordPress.
Env: CPANEL_HOST, CPANEL_USER, CPANEL_TOKEN. Usage: setup.py check|install|repair <hostname> <short-name> [profile]
  profile  standard (Elementor sites, the default) or news (default block theme, no page builder;
           permalinks /year/month/day/name/, time zone Asia/Kolkata, search engines not discouraged)
  check    read-only: what exists on the account, and where <hostname> resolves
  install  <hostname> (subdomain of a domain already on the account, else addon domain wp.<domain>) in its own folder outside public_html, database and user,
           WordPress + theme + plugins, wp-config.php, noindex .htaccess, AutoSSL run
The database password and salts are generated here and go only into wp-config.php; never printed.
The WordPress admin account is NOT created: the owner does that at https://<hostname>/wp-admin/install.php.
"""
import io
import os
import re
import secrets
import socket
import sys
import time
import zipfile
from pathlib import Path

import requests

PHASE, HOST, SHORT = sys.argv[1], sys.argv[2].lower(), sys.argv[3].lower()
PROFILE = sys.argv[4] if len(sys.argv) > 4 else "standard"
if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", HOST) or not re.fullmatch(r"[a-z0-9]{3,10}", SHORT):
    sys.exit("bad hostname; short name must be 3-10 lower-case letters/digits")
USER = os.environ["CPANEL_USER"]
BASE = f"https://{os.environ['CPANEL_HOST']}:2083"
S = requests.Session()
S.headers["Authorization"] = f"cpanel {USER}:{os.environ['CPANEL_TOKEN']}"
# theme None: whichever theme the downloaded WordPress names as its default
PROFILES = {
    "standard": ("hello-elementor", ["elementor", "header-footer-elementor", "insert-headers-and-footers",
                                     "seo-by-rank-math", "updraftplus", "webp-uploads", "easy-mcp-ai"]),
    "news": (None, ["wordpress-importer", "insert-headers-and-footers", "seo-by-rank-math",
                    "updraftplus", "easy-mcp-ai"]),
}
if PROFILE not in PROFILES:
    sys.exit("profile must be " + " or ".join(PROFILES))
THEME, PLUGINS = PROFILES[PROFILE]
DB = f"{USER[:8]}_{SHORT}"


def call(path, data=None, files=None):
    """The host's firewall sometimes answers with a wait page instead of JSON: retry."""
    for attempt in range(4):
        r = S.post(BASE + path, data=data, files=files, timeout=600)
        try:
            return r.json()
        except ValueError:
            print(f"  cPanel answered HTTP {r.status_code} without JSON (try {attempt + 1}/4)")
            time.sleep(60)
    sys.exit(f"cPanel gave no JSON for {path}")


def uapi(module, func, files=None, **data):
    body = call(f"/execute/{module}/{func}", data, files)
    body = body.get("result") or body
    if not body.get("status"):
        raise RuntimeError(f"{module}::{func}: {body.get('errors')}")
    return body.get("data")


def api2(module, func, **data):
    data.update(cpanel_jsonapi_module=module, cpanel_jsonapi_func=func,
                cpanel_jsonapi_apiversion=2, cpanel_jsonapi_user=USER)
    res = call("/json-api/cpanel", data).get("cpanelresult") or {}
    rows = res.get("data") or []
    bad = [x for x in rows if isinstance(x, dict) and str(x.get("result", 1)) == "0"]
    if res.get("error") or bad or not (res.get("event") or {}).get("result"):
        raise RuntimeError(f"{module}::{func}: {res.get('error') or [b.get('reason') for b in bad]}")
    return rows


def docroot():
    doms = uapi("DomainInfo", "list_domains")
    if HOST not in (doms.get("addon_domains") or []) + (doms.get("sub_domains") or []):
        return None
    info = uapi("DomainInfo", "single_domain_data", domain=HOST)
    return info["documentroot"].rstrip("/")


def account_domains():
    doms = uapi("DomainInfo", "list_domains")
    return [doms.get("main_domain")] + (doms.get("addon_domains") or []) + (doms.get("parked_domains") or [])


def names(rows, key):
    return [x.get(key) if isinstance(x, dict) else x for x in rows or []]


def files_in(path):
    return [f["file"] for f in uapi("Fileman", "list_files", dir=path, show_hidden=1)]


def status():
    root = docroot()
    try:
        print("inodes used:", uapi("Quota", "get_quota_info").get("inodes_used"))
    except RuntimeError as e:
        print(f"inodes not readable: {e}")
    print(f"{HOST} on cPanel:", f"yes, folder {root}" if root else "not yet")
    parent = HOST.split(".", 1)[1]
    print(f"{parent} on cPanel:", "yes" if parent in account_domains() else "no")
    print(f"database {DB}:", "exists" if DB in names(uapi("Mysql", "list_databases"), "database") else "not yet")
    if root:
        print("WordPress files:", "present" if "wp-load.php" in files_in(root) else "none")
    try:
        print(f"{HOST} resolves to", socket.gethostbyname(HOST))
    except OSError:
        print(f"{HOST} does not resolve yet (add the A record)")
    if root:
        # Why AutoSSL could not issue a certificate (domain names and reasons only)
        try:
            rows = uapi("SSL", "get_autossl_problems") or []
            mine = [r for r in rows if HOST in str(r.get("domain", ""))]
            for r in mine:
                print(f"AutoSSL: {r.get('domain')} ({r.get('time')}): {r.get('problem')}")
            print(f"AutoSSL problems listed for {HOST} names: {len(mine)}")
        except RuntimeError as e:
            print(f"AutoSSL problems not readable: {e}")


def fetch(url):
    r = requests.get(url, timeout=300)
    r.raise_for_status()
    return zipfile.ZipFile(io.BytesIO(r.content))


def put(out, name, data, mode=0o644):
    """Without a mode, zip entries extract as 0600 and Apache cannot read them (403)."""
    info = zipfile.ZipInfo(name, time.localtime()[:6])
    info.external_attr = (0o100000 | mode) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    out.writestr(info, data)


def add(out, src, prefix, strip="", skip=()):
    for i in src.infolist():
        name = i.filename[len(strip):] if i.filename.startswith(strip) else i.filename
        if i.is_dir() or not name or name.startswith(skip):
            continue
        if name.startswith("/") or ".." in name.split("/"):
            sys.exit("Unsafe path in a downloaded zip")
        put(out, prefix + name, src.read(i))


def download_link(kind, slug):
    r = requests.get(f"https://api.wordpress.org/{kind}s/info/1.2/",
                     params={"action": f"{kind}_information", "request[slug]": slug}, timeout=60)
    r.raise_for_status()
    info = r.json()
    print(f"  {kind} {slug} {info['version']}")
    return info["download_link"]


def wp_config():
    keys = "AUTH_KEY SECURE_AUTH_KEY LOGGED_IN_KEY NONCE_KEY AUTH_SALT SECURE_AUTH_SALT LOGGED_IN_SALT NONCE_SALT"
    password = secrets.token_urlsafe(24) + "!9a"
    if DB in names(uapi("Mysql", "list_users"), "user"):
        uapi("Mysql", "set_password", user=DB, password=password)
    else:
        uapi("Mysql", "create_user", name=DB, password=password)
    if DB not in names(uapi("Mysql", "list_databases"), "database"):
        uapi("Mysql", "create_database", name=DB)
    uapi("Mysql", "set_privileges_on_database", user=DB, database=DB, privileges="ALL PRIVILEGES")
    lines = ["<?php"]
    for k, v in (("DB_NAME", DB), ("DB_USER", DB), ("DB_PASSWORD", password), ("DB_HOST", "localhost"),
                 ("DB_CHARSET", "utf8mb4"), ("DB_COLLATE", "")):
        lines.append(f"define( '{k}', '{v}' );")
    lines += [f"define( '{k}', '{secrets.token_urlsafe(48)}' );" for k in keys.split()]
    lines += [f"$table_prefix = 'wp{secrets.token_hex(2)}_';", "define( 'WP_DEBUG', false );",
              "if ( ! defined( 'ABSPATH' ) ) { define( 'ABSPATH', __DIR__ . '/' ); }",
              "require_once ABSPATH . 'wp-settings.php';"]
    return "\n".join(lines) + "\n"


HTACCESS = """# noindex: this is the editing copy of the site
<IfModule mod_headers.c>
Header always set X-Robots-Tag "noindex, nofollow"
</IfModule>
<IfModule mod_rewrite.c>
RewriteEngine On
RewriteCond %{HTTPS} off
RewriteCond %{REQUEST_URI} !^/\\.well-known/
RewriteRule ^ https://%{HTTP_HOST}%{REQUEST_URI} [L,R=301]
</IfModule>
# BEGIN WordPress
<IfModule mod_rewrite.c>
RewriteEngine On
RewriteRule .* - [E=HTTP_AUTHORIZATION:%{HTTP:Authorization}]
RewriteBase /
RewriteRule ^index\\.php$ - [L]
RewriteCond %{REQUEST_FILENAME} !-f
RewriteCond %{REQUEST_FILENAME} !-d
RewriteRule . /index.php [L]
</IfModule>
# END WordPress
"""


def package(config=None):
    """One zip of WordPress, theme, plugins and our files; config is wp-config.php, if it is to be written."""
    print("Downloading from wordpress.org")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as out:
        core = fetch("https://wordpress.org/latest.zip")
        add(out, core, "", "wordpress/", ("wp-content/plugins/", "wp-content/themes/"))
        theme = THEME
        if not theme:
            found = re.search(r"'WP_DEFAULT_THEME',\s*'([a-z0-9-]+)'",
                              core.read("wordpress/wp-includes/default-constants.php").decode())
            if not found:
                sys.exit("WordPress names no default theme; nothing changed")
            theme = found.group(1)
        add(out, fetch(download_link("theme", theme)), "wp-content/themes/")
        for slug in PLUGINS:
            add(out, fetch(download_link("plugin", slug)), "wp-content/plugins/")
        for d in ("wp-content/plugins/", "wp-content/themes/"):
            put(out, d + "index.php", "<?php // Silence is golden.\n")
        first_run = (Path(__file__).parent / "ab-first-run.php").read_text()
        marks = {"$profile = 'standard';": f"$profile = '{PROFILE}';", "$theme   = 'hello-elementor';": f"$theme   = '{theme}';"}
        for old, new in marks.items():
            if first_run.count(old) != 1:
                sys.exit(f"ab-first-run.php lacks the line {old}")
            first_run = first_run.replace(old, new)
        put(out, "wp-content/mu-plugins/ab-first-run.php", first_run)
        put(out, ".htaccess", HTACCESS)
        if config:
            put(out, "wp-config.php", config, 0o600)
    return buf.getvalue()


def upload(root, data):
    home = uapi("DomainInfo", "single_domain_data", domain=HOST)["homedir"].rstrip("/")
    name = f"ab-wp-setup-{secrets.token_hex(6)}.zip"
    # Home folder, outside every web root: the zip can hold wp-config.php
    res = uapi("Fileman", "upload_files", files={"file-1": (name, data)}, dir=home)
    if res.get("failed"):
        sys.exit(f"Upload failed: {[u.get('reason') for u in res.get('uploads', [])]}")
    try:
        api2("Fileman", "fileop", op="extract", sourcefiles=f"{home}/{name}", destfiles=root, doubledecode=0)
    finally:
        api2("Fileman", "fileop", op="unlink", sourcefiles=f"{home}/{name}", doubledecode=0)


def htaccess_mode(root):
    for f in uapi("Fileman", "list_files", dir=root, show_hidden=1, include_permissions=1):
        if f["file"] == ".htaccess":
            return str(f.get("nicemode"))


def repair():
    """Re-extracts an install whose files came out unreadable (0600). Keeps wp-config.php."""
    root = docroot()
    mode = root and htaccess_mode(root)
    if mode not in ("0600", "600"):
        sys.exit(f"Nothing to repair (.htaccess mode {mode}); nothing changed")
    upload(root, package())
    mode = htaccess_mode(root)
    print(f".htaccess mode is now {mode}")
    if mode not in ("0644", "644"):
        sys.exit("Permissions unchanged")


def install():
    root = docroot()
    if not root:
        main = uapi("DomainInfo", "list_domains")["main_domain"]
        label, parent = HOST.split(".", 1)
        # The parent domain is already on the account (main, addon or parked): a subdomain of it, so
        # its nameservers can stay where they are
        if parent in account_domains():
            uapi("SubDomain", "addsubdomain", domain=label, rootdomain=parent, dir=HOST)
        elif label == "wp":
            api2("AddonDomain", "addaddondomain", newdomain=HOST, subdomain=SHORT, dir=HOST)
        else:
            sys.exit(f"hostname must be wp.<domain> or <name>.{main}")
        root = docroot()
        if not root:
            sys.exit(f"{HOST} not listed after creating it")
        print(f"Created {HOST}")
    if "public_html" in root.split("/") and not root.endswith("/" + HOST):
        sys.exit(f"Unexpected folder {root}; stopping")
    if {"wp-load.php", "wp-config.php"} & set(files_in(root)):
        sys.exit(f"WordPress files already in {root}; nothing changed")

    data = package(wp_config())
    print(f"Database {DB} ready. Uploading {len(data) // 1_000_000} MB")
    upload(root, data)
    have = set(files_in(root))
    if not {"wp-load.php", "wp-config.php", ".htaccess"} <= have:
        sys.exit("Extract finished but WordPress files are missing")
    print(f"WordPress files in {root}")
    try:
        uapi("SSL", "start_autossl_check")
        print("AutoSSL run started")
    except RuntimeError as e:
        print(f"AutoSSL not started ({e}); it also runs nightly")


if PHASE == "install":
    install()
elif PHASE == "repair":
    repair()
elif PHASE != "check":
    sys.exit("phase must be check, install or repair")
status()
if PHASE == "install":
    print(f"Next: open https://{HOST}/wp-admin/install.php and create the admin account.")
