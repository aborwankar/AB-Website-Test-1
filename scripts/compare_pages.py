#!/usr/bin/env python3
"""
Compare every page of two copies of a site: position, size, font and colours of each element, on a
desktop and a phone screen, plus new console errors and failed requests. For checking a preview
against the live site before a change goes out (check.yml, all_pages=yes).
Usage: python3 scripts/compare_pages.py https://before.example https://preview.example.pages.dev [part/parts]
"""
import re
import sys
import urllib.parse
import urllib.request
from playwright.sync_api import sync_playwright

before, after = sys.argv[1].rstrip("/"), sys.argv[2].rstrip("/")
part, parts = (int(x) for x in (sys.argv[3] if len(sys.argv) > 3 else "1/1").split("/"))
UA = {"User-Agent": "Mozilla/5.0 (compatible; site-compare)"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def pages():
    todo, out = [before + "/sitemap_index.xml"], []
    while todo:
        for loc in re.findall(r"<loc>\s*([^<\s]+)", get(todo.pop())):
            path = urllib.parse.urlsplit(loc).path or "/"
            if path.endswith(".xml"):
                todo.append(before + path)
            elif not re.search(r"\.\w{2,5}$", path) and path not in out:
                out.append(path)
    return sorted(out)


STILL = "*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}.elementor-invisible{visibility:visible!important}"
SHAPE = """() => [...document.querySelectorAll('body *')].filter(e => !e.closest('svg,script,style,noscript,dialog,iframe,.swiper-wrapper,[id*=zsiq],[class*=zsiq]') || e.tagName === 'svg').map(e => {
  const r = e.getBoundingClientRect(), c = getComputedStyle(e);
  if (!r.width || !r.height || c.visibility === 'hidden') return null;
  return [e.tagName + '.' + String(e.getAttribute('class') || '').split(' ').slice(0, 3).join('.') + (e.children.length ? '' : ' "' + e.textContent.trim().slice(0, 30) + '"'),
          [r.left + scrollX, r.top + scrollY, r.width, r.height].map(Math.round).join(','),
          [c.fontSize, c.fontWeight, c.fontFamily.split(',')[0], c.color, c.backgroundColor, c.textAlign].join(' ').replace(/rgba\([^)]*, 0\)/g, 'transparent')]; }).filter(Boolean)"""


def look(ctx, url):
    page = ctx.new_page()
    bad = []
    page.on("console", lambda m: bad.append("console: " + m.text[:160]) if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.on("pageerror", lambda e: bad.append("script error: " + str(e)[:160]))
    # Only this site's own files: chat and analytics services refuse a preview address anyway
    page.on("response", lambda r: bad.append(f"HTTP {r.status} {urllib.parse.urlsplit(r.url).path}")
            if r.status >= 400 and urllib.parse.urlsplit(r.url).netloc in url else None)
    try:
        page.goto(url, wait_until="load", timeout=45000)
        page.add_style_tag(content=STILL)
        page.evaluate("async () => { for (let y = 0; y < document.body.scrollHeight; y += 700) { scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); } scrollTo(0, 0); await document.fonts.ready; }")
        page.wait_for_timeout(900)
        return page.evaluate(SHAPE), bad
    finally:
        page.close()


paths = [p for i, p in enumerate(pages()) if i % parts == part - 1]
print(f"{len(paths)} pages: {before} -> {after}", flush=True)
differ = 0
with sync_playwright() as p:
    browser = p.chromium.launch()
    for name, opts in (("desktop", {"viewport": {"width": 1366, "height": 900}}),
                       ("phone", {"viewport": {"width": 412, "height": 915}, "is_mobile": True})):
        ctx = browser.new_context(**opts)
        for path in paths:
            try:
                (a, abad), (b, bbad) = look(ctx, before + path), look(ctx, after + path)
            except Exception as e:
                print(f"ERROR {name} {path}: {str(e).splitlines()[0][:160]}", flush=True)
                differ += 1
                continue
            sa, sb = {tuple(x) for x in a}, {tuple(x) for x in b}
            gone, new = [x for x in a if tuple(x) not in sb], [x for x in b if tuple(x) not in sa]
            errs = [x for x in dict.fromkeys(bbad) if x not in abad]
            ok = not gone and not new and not errs
            differ += not ok
            print(f"{'same  ' if ok else 'DIFFER'} {name} {path}  elements {len(a)} -> {len(b)}, changed {max(len(gone), len(new))}", flush=True)
            for x in gone[:4]:
                print("    before:", " | ".join(x))
            for x in new[:4]:
                print("    after: ", " | ".join(x))
            for x in errs[:6]:
                print("    new error:", x)
        ctx.close()
    browser.close()
print(f"Done: {differ} of {2 * len(paths)} page views differ")
