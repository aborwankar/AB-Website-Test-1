#!/usr/bin/env python3
"""
cPanel UAPI steps of a site migration (no SSH needed: the host doesn't allow it).
Env: CPANEL_URL (e.g. https://mail.dictummedia.com:2083), CPANEL_USER, CPANEL_API_TOKEN.
Usage: cpanel.py <phase> <domain> [cloudflare-ip ...]
  status  read-only: TTL and value of the records the migration touches, whether wp.<domain> exists
  prep    TTL 300 on @ A, www, mail A, MX, SPF TXT, DKIM TXT, autodiscover, autoconfig
          (values unchanged), then creates wp.<domain> on the site's document root if missing
  golive  old cPanel zone: @ A -> the given Cloudflare IPs, TTL 300 (other records unchanged)
  wptoken adds define( 'AB_STATIC_GH_TOKEN', ... ) to wp-config.php in the site's own folder (value from env
          AB_STATIC_GH_TOKEN, never printed), above "That's all, stop editing!". Skips if defined.
          Backs wp-config.php up to the home folder first (outside the web root) and checks the
          new file with php -l before saving.
Every write is read back and compared.
"""
import base64
import ipaddress
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

PHASE, D = sys.argv[1], sys.argv[2].lower().rstrip(".")
BASE = os.environ["CPANEL_URL"].rstrip("/")
AUTH = f"cpanel {os.environ['CPANEL_USER']}:{os.environ['CPANEL_API_TOKEN']}"
CF_NETS = [ipaddress.ip_network(n) for n in (
    "173.245.48.0/20 103.21.244.0/22 103.22.200.0/22 103.31.4.0/22 141.101.64.0/18 108.162.192.0/18 "
    "190.93.240.0/20 188.114.96.0/20 197.234.240.0/22 198.41.128.0/17 162.158.0.0/15 104.16.0.0/13 "
    "104.24.0.0/14 172.64.0.0/13 131.0.72.0/22").split()]


def uapi(module, func, params=()):
    """GET /execute/Module/func with repeated params; fails on errors."""
    url = f"{BASE}/execute/{module}/{func}"
    data = urllib.parse.urlencode(list(params)).encode() if params else None
    req = urllib.request.Request(url, data=data, headers={"Authorization": AUTH})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = json.load(r)
    if not body.get("status"):
        sys.exit(f"cPanel {module}::{func} failed: {body.get('errors')}")
    return body.get("data")


def b64(s):
    return base64.b64decode(s).decode()


def zone():
    """Records as dicts: line, name (FQDN, no dot), type, ttl, data (list of strings), dname (as cPanel gives it)."""
    out, serial = [], None
    for r in uapi("DNS", "parse_zone", [("zone", D)]):
        if r.get("type") != "record":
            continue
        name = b64(r["dname_b64"]).rstrip(".")
        fq = D if name in ("", "@", D) else (name if name.endswith("." + D) else f"{name}.{D}")
        data = [b64(x) for x in r.get("data_b64", [])]
        if r["record_type"] == "SOA":
            serial = data[2]
        out.append({"line": r["line_index"], "name": fq, "dname": b64(r["dname_b64"]),
                    "type": r["record_type"], "ttl": int(r["ttl"]), "data": data})
    return out, serial


def targets(recs):
    """The records the migration lowers: never anything else."""
    pick = []
    for r in recs:
        n, t, v = r["name"], r["type"], " ".join(r["data"])
        if (n == D and t in ("A", "MX")) or (n == D and t == "TXT" and v.startswith("v=spf1")) \
                or (n == f"www.{D}" and t in ("A", "CNAME")) or (n == f"mail.{D}" and t == "A") \
                or (n == f"default._domainkey.{D}" and t == "TXT") \
                or (n in (f"autodiscover.{D}", f"autoconfig.{D}") and t in ("A", "CNAME")):
            pick.append(r)
    return pick


def show(recs):
    for r in recs:
        print(f"  {r['name']} {r['type']} ttl={r['ttl']} {' '.join(r['data'])[:90]}")


def edit(serial, edits=(), adds=(), removes=()):
    params = [("zone", D), ("serial", serial)]
    params += [("edit", json.dumps(e)) for e in edits]
    params += [("add", json.dumps(a)) for a in adds]
    params += [("remove", str(i)) for i in removes]
    uapi("DNS", "mass_edit_zone", params)


def wp_exists():
    subs = uapi("DomainInfo", "list_domains").get("sub_domains", [])
    return f"wp.{D}" in subs


def wptoken():
    tok = os.environ.get("AB_STATIC_GH_TOKEN", "")
    if not re.fullmatch(r"(github_pat_|ghp_)[A-Za-z0-9_]{20,255}", tok):
        sys.exit("AB_STATIC_GH_TOKEN secret missing or not a GitHub token")
    info = uapi("DomainInfo", "single_domain_data", [("domain", D)])
    root, home = info["documentroot"].rstrip("/"), info.get("homedir", "").rstrip("/")
    # Only the site's own folder: the folder above can be another site's (addon domains)
    d = root
    cur = uapi("Fileman", "get_file_content", [("dir", d), ("file", "wp-config.php")])["content"]
    if not cur:
        sys.exit(f"wp-config.php in {root} is empty or missing")
    print(f"wp-config.php found in {d}")
    if re.search(r"""define\s*\(\s*['"]AB_STATIC_GH_TOKEN['"]""", cur):
        print("AB_STATIC_GH_TOKEN is already defined; nothing changed")
        return
    line = f"define( 'AB_STATIC_GH_TOKEN', '{tok}' ); // static site deploy trigger, added by migrate.yml\n"
    m = re.search(r"^.*That's all, stop editing.*$", cur, re.M) or re.search(r"^.*require_once.*wp-settings\.php.*$", cur, re.M)
    if not m:
        sys.exit("No \"That's all, stop editing\" or wp-settings.php line to put the define above")
    new = cur[:m.start()] + line + "\n" + cur[m.start():]
    with tempfile.NamedTemporaryFile("w", suffix=".php", delete=False) as f:
        f.write(new)
    try:
        lint = subprocess.run(["php", "-l", f.name], capture_output=True, text=True)
    finally:
        os.unlink(f.name)
    if lint.returncode != 0:
        sys.exit("php -l rejected the edited wp-config.php; nothing saved")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
    bak = f"wp-config.{D}.bak-{stamp}.php"
    uapi("Fileman", "save_file_content", [("dir", home), ("file", bak), ("content", cur)])
    back = uapi("Fileman", "get_file_content", [("dir", home), ("file", bak)])["content"]
    if back != cur:
        sys.exit("Backup read-back differs; nothing changed in wp-config.php")
    print(f"Backup: {home}/{bak} (outside the web root)")
    uapi("Fileman", "save_file_content", [("dir", d), ("file", "wp-config.php"), ("content", new)])
    after = uapi("Fileman", "get_file_content", [("dir", d), ("file", "wp-config.php")])["content"]
    if after != new:
        sys.exit(f"wp-config.php read-back differs; restore it from {home}/{bak}")
    print("AB_STATIC_GH_TOKEN added to wp-config.php (value not shown)")


if PHASE == "wptoken":
    wptoken()
    sys.exit(0)
recs, serial = zone()
if PHASE == "status":
    print(f"cPanel zone {D} (serial {serial}): records the migration touches")
    show(targets(recs))
    print(f"wp.{D} subdomain:", "exists" if wp_exists() else "not created yet")

elif PHASE == "prep":
    pick = [r for r in targets(recs) if r["ttl"] != 300]
    if pick:
        old_max = max(r["ttl"] for r in pick)
        edit(serial, edits=[{"line_index": r["line"], "dname": r["dname"], "ttl": 300,
                             "record_type": r["type"], "data": r["data"]} for r in pick])
        after, _ = zone()
        byline = {r["line"]: r for r in after}
        for r in pick:
            a = byline.get(r["line"])
            ok = a and a["ttl"] == 300 and a["data"] == r["data"] and a["type"] == r["type"]
            print(f"  {'ok ' if ok else 'MISMATCH '}{r['name']} {r['type']} ttl {r['ttl']} -> {a and a['ttl']}")
            if not ok:
                sys.exit("Read-back differs; check the zone in cPanel")
        ready = datetime.now(timezone.utc) + timedelta(seconds=old_max)
        print(f"TTLs lowered. Old caches expire by {ready:%Y-%m-%d %H:%M} UTC; switch nameservers after that.")
    else:
        print("TTLs already 300")
    if wp_exists():
        print(f"wp.{D} already exists")
    else:
        info = uapi("DomainInfo", "single_domain_data", [("domain", D)])
        root, home = info["documentroot"], info.get("homedir", "")
        rel = root[len(home):].lstrip("/") if home and root.startswith(home) else root
        uapi("SubDomain", "addsubdomain", [("domain", "wp"), ("rootdomain", D), ("dir", rel)])
        print(f"Created wp.{D} -> {rel}" if wp_exists() else f"wp.{D} not listed after creating it")
        print("AutoSSL adds its certificate on its next run (cPanel -> SSL/TLS Status).")

elif PHASE == "golive":
    ips = sorted(set(sys.argv[3:]))
    if len(ips) < 1 or not all(any(ipaddress.ip_address(i) in n for n in CF_NETS) for i in ips):
        sys.exit(f"Need Cloudflare IPs for {D}, got {ips}: is the zone active and @ proxied?")
    apex = [r for r in recs if r["name"] == D and r["type"] == "A"]
    have = sorted(r["data"][0] for r in apex)
    if have == ips and all(r["ttl"] == 300 for r in apex):
        print(f"Old zone @ A already {ips}")
    else:
        dname = apex[0]["dname"] if apex else D + "."
        edits = [{"line_index": r["line"], "dname": r["dname"], "ttl": 300, "record_type": "A", "data": [ip]}
                 for r, ip in zip(apex, ips)]
        adds = [{"dname": dname, "ttl": 300, "record_type": "A", "data": [ip]} for ip in ips[len(apex):]]
        removes = [r["line"] for r in apex[len(ips):]]
        print(f"Old zone @ A: {have} -> {ips}")
        edit(serial, edits, adds, removes)
        after, _ = zone()
        now = sorted(r["data"][0] for r in after if r["name"] == D and r["type"] == "A")
        print("  read back:", now)
        if now != ips:
            sys.exit("Read-back differs; check the zone in cPanel")
else:
    sys.exit(f"Unknown phase {PHASE}")
