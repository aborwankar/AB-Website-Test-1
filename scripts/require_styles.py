#!/usr/bin/env python3
"""List every stylesheet that an exported page asks for but the export doesn't hold, with the pages
that need it. Also lists stylesheets that hold a web page (a firewall's answer) instead of styles.
Prints nothing and ends with 0 when every page has its styles; ends with 1 otherwise.
Usage: python3 scripts/require_styles.py <site-folder> [https://the-public-address]"""
import os
import sys
import urllib.parse
from html.parser import HTMLParser

out = os.path.abspath(sys.argv[1])
host = urllib.parse.urlsplit(sys.argv[2] if len(sys.argv) > 2 else "").netloc.lower()


class Links(HTMLParser):
    """Stylesheet addresses of one page (links inside comments and scripts don't count)."""
    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "link" and "stylesheet" in (a.get("rel") or "").lower().split() and a.get("href"):
            self.found.append(a["href"].strip())


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


missing, not_css = {}, []
for root, _, files in os.walk(out):
    for name in files:
        full = os.path.join(root, name)
        where = "/" + os.path.relpath(full, out).replace(os.sep, "/")
        if name.endswith(".css"):
            with open(full, "rb") as f:
                if f.read(200).lstrip(b"\xef\xbb\xbf \t\r\n").lower().startswith((b"<!doctype", b"<html")):
                    not_css.append(where)
        elif name.endswith(".html"):
            page = where[:-len("index.html")] if name == "index.html" else where
            p = Links()
            p.feed(read(full))
            for href in p.found:
                u = urllib.parse.urlsplit(urllib.parse.urljoin("https://this-site" + page, href))
                if u.netloc.lower() not in ("this-site", host):
                    continue                       # another site's stylesheet
                path = urllib.parse.unquote(u.path)
                if path.lower().endswith(".css") and not os.path.isfile(os.path.join(out, path.lstrip("/"))):
                    missing.setdefault(path, set()).add(page)

for path, pages in sorted(missing.items(), key=lambda kv: (-len(kv[1]), kv[0])):
    print(f"missing: {path}  needed by {len(pages)} page(s), e.g. {', '.join(sorted(pages)[:3])}")
for path in sorted(not_css):
    print(f"not a stylesheet: {path} holds a web page, probably the server's firewall page")
sys.exit(1 if missing or not_css else 0)
