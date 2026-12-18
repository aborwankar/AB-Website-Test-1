#!/usr/bin/env python3
"""Check that every static rule in sites/<site>/redirects.txt redirects as written on the live domain.

Usage: python3 scripts/check_redirects.py <site> [base_url]
Lines: "/source /target code". Placeholder rules (":name") are skipped.
Exit 1 if any rule differs. Targets compared ignoring a trailing slash on off-site URLs.
"""
import sys, urllib.request, urllib.error

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None

def main():
    site = sys.argv[1]
    base = (sys.argv[2] if len(sys.argv) > 2 else f"https://{site}.com").rstrip("/")
    opener = urllib.request.build_opener(NoRedirect)
    bad = total = 0
    for line in open(f"sites/{site}/redirects.txt", encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or ":" in line.split()[0]:
            continue
        src, dst, code = line.split()
        want = dst if dst.startswith("http") else base + dst
        total += 1
        try:
            r = opener.open(urllib.request.Request(base + src, headers={"User-Agent": "redirect-check"}), timeout=20)
            got_code, got = r.status, ""
        except urllib.error.HTTPError as e:
            got_code, got = e.code, e.headers.get("Location", "")
        if got and not got.startswith("http"):
            got = base + got
        same = got.rstrip("/") == want.rstrip("/") if want.startswith("http") and not want.startswith(base) else got == want
        if got_code != int(code) or not same:
            bad += 1
            print(f"FAIL {src}: got {got_code} {got} want {code} {want}")
    print(f"{total - bad}/{total} redirects OK")
    sys.exit(1 if bad else 0)

main()
