#!/usr/bin/env python3
"""Read-only. Compares a BIND zone file (from zonefile.sh) with the records already in a
Cloudflare zone (JSON from GET /zones/<id>/dns_records).

Writes to stdout the zone-file lines whose record Cloudflare does not have yet, ready for
the import endpoint. Reports to stderr what is missing and what Cloudflare has that the
current nameserver does not (left alone: nothing is ever deleted here).

Usage: zonediff.py <zonefile> <cloudflare_records.json>
"""
import json
import sys


def host(s):
    return s.strip().rstrip(".").lower()


def txt(s):
    s = s.strip()
    if s.startswith('"') and s.endswith('"'):
        # dig and Cloudflare both split long TXT values into "a" "b" chunks
        s = s[1:-1].replace('" "', "")
    return s.replace('\\"', '"')


def key_from_zone(name, rtype, data):
    rtype = rtype.upper()
    parts = data.split()
    if rtype in ("A", "AAAA"):
        val = data.strip().lower()
    elif rtype == "CNAME":
        val = host(data)
    elif rtype == "MX":
        val = f"{int(parts[0])} {host(parts[1])}"
    elif rtype == "SRV":
        val = f"{int(parts[0])} {int(parts[1])} {int(parts[2])} {host(parts[3])}"
    elif rtype == "TXT":
        val = txt(data)
    elif rtype == "CAA":
        val = f"{int(parts[0])} {parts[1].lower()} {parts[2].strip(chr(34))}"
    else:
        val = data.strip()
    return (host(name), rtype, val)


def key_from_cf(r):
    rtype = r["type"].upper()
    content = str(r.get("content", ""))
    d = r.get("data") or {}
    if rtype == "MX":
        return key_from_zone(r["name"], rtype, f"{r.get('priority', 0)} {content}")
    if rtype == "SRV":
        if d:
            return key_from_zone(r["name"], rtype, f"{d['priority']} {d['weight']} {d['port']} {d['target']}")
        p = content.split()
        if len(p) == 3:  # some API versions leave priority out of content
            return key_from_zone(r["name"], rtype, f"{r.get('priority', 0)} {content}")
    if rtype == "CAA" and d:
        return key_from_zone(r["name"], rtype, f"{d['flags']} {d['tag']} {d['value']}")
    return key_from_zone(r["name"], rtype, content)


def main(zonefile, cf_json):
    with open(cf_json, encoding="utf-8") as f:
        cf = json.load(f)
    cf = cf.get("result", cf)
    have = {}
    for r in cf:
        try:
            have[key_from_cf(r)] = r
        except (KeyError, ValueError, IndexError):
            print(f"  (could not read Cloudflare record {r.get('type')} {r.get('name')})", file=sys.stderr)
    seen, missing = set(), []
    with open(zonefile, encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.startswith(";"):
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 5:
                continue
            k = key_from_zone(cols[0], cols[3], cols[4])
            seen.add(k)
            if k not in have:
                missing.append(line.rstrip("\n"))
                print(f"  missing in Cloudflare: {k[0]} {k[1]} {k[2][:70]}", file=sys.stderr)
    for k, r in sorted(have.items()):
        if k not in seen:
            print(f"  only in Cloudflare (left as is): {k[0]} {k[1]} {k[2][:70]}"
                  f"{' (proxied)' if r.get('proxied') else ''}", file=sys.stderr)
    print(f"Zone file: {len(seen)} records; Cloudflare: {len(have)}; missing: {len(missing)}", file=sys.stderr)
    for line in missing:
        print(line)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
