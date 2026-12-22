#!/usr/bin/env python3
"""Print every exported page that holds MARKUP but has neither LINK_ID in its HTML nor a merged
stylesheet (/assets-css/<hash>.css) containing SELECTOR. Prints nothing when all pages are fine.
Usage: python3 scripts/require_css.py <site-folder> <MARKUP> <LINK_ID> <SELECTOR>"""
import os
import re
import sys

out, markup, link_id, selector = sys.argv[1:5]
has = {}


def merged_has(name):
    if name not in has:
        path = os.path.join(out, "assets-css", name)
        has[name] = os.path.isfile(path) and selector in open(path, encoding="utf-8", errors="replace").read()
    return has[name]


for root, _, files in os.walk(out):
    for f in files:
        if f.endswith(".html"):
            path = os.path.join(root, f)
            html = open(path, encoding="utf-8", errors="replace").read()
            if markup in html and link_id not in html \
                    and not any(merged_has(n) for n in re.findall(r"/assets-css/([0-9a-f]+\.css)", html)):
                print(path)
