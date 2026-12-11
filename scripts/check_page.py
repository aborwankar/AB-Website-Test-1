#!/usr/bin/env python3
"""
Compare a page on the live WordPress site with the same page on the static copy:
drop caps rendered, failed requests and console errors. Used by check.yml.
Usage: python3 scripts/check_page.py https://live.example /path/ https://copy.pages.dev
"""
import sys
from playwright.sync_api import sync_playwright

live, path, copy = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3].rstrip("/")

PROBE = """() => ({
  dropCapWidgets: document.querySelectorAll('.elementor-drop-cap-yes').length,
  dropCapsRendered: document.querySelectorAll('.elementor-drop-cap').length,
  elementorFrontend: typeof window.elementorFrontend !== 'undefined',
  elementorReady: !!(window.elementorFrontend && window.elementorFrontend.elementsHandler),
  title: document.title,
  canonical: (document.querySelector('link[rel=canonical]')||{}).href || null,
  metaRobots: (document.querySelector('meta[name=robots]')||{}).content || null,
  metaDescription: ((document.querySelector('meta[name=description]')||{}).content || '').slice(0, 80),
  schemaTypes: [...document.querySelectorAll('script[type="application/ld+json"]')].map(s => {
    try { const j = JSON.parse(s.textContent); const g = j['@graph'] || [j];
          return g.map(x => x['@type']).flat().join(','); } catch (e) { return 'unparseable'; } }),
})"""

with sync_playwright() as p:
    browser = p.chromium.launch()
    for label, base in (("LIVE", live), ("COPY", copy)):
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        failed, errors, scripts = [], [], []
        page.on("response", lambda r: failed.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        page.on("requestfailed", lambda r: failed.append(f"FAILED {r.url} ({r.failure})"))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"PAGE ERROR: {e}"))
        page.on("request", lambda r: scripts.append(r.url) if r.resource_type == "script" else None)
        styles = []
        page.on("response", lambda r: styles.append(f"{r.status} {r.request.resource_type} {r.url}") if r.request.resource_type in ("stylesheet", "font") else None)
        url = base + path
        resp = page.goto(url, wait_until="networkidle", timeout=90000)
        hd = resp.headers if resp else {}
        print(f"  [{label}] status {resp.status if resp else '-'} server={hd.get('server')} x-robots-tag={hd.get('x-robots-tag')} cf-ray={'yes' if hd.get('cf-ray') else 'no'} final={page.url}")
        page.mouse.wheel(0, 4000)            # trigger lazy handlers
        page.wait_for_timeout(4000)
        info = page.evaluate(PROBE)
        page.mouse.wheel(0, -10000); page.wait_for_timeout(1000)
        page.screenshot(path=f"shot-{label.lower()}.png", full_page=False)
        print(f"===== {label}: {url}")
        for k, v in info.items():
            print(f"  {k}: {v}")
        print(f"  failed requests ({len(failed)}):")
        for f in failed[:40]:
            print("    " + f)
        print(f"  console errors ({len(errors)}):")
        for e in errors[:20]:
            print("    " + e[:300])
        print(f"  stylesheets and fonts ({len(styles)}):")
        for x in styles[:60]:
            print("    " + x[:170])
        fams = page.evaluate("() => [...new Set([...document.querySelectorAll('h1,h2,h3,p,a,li')].slice(0,200).map(e => getComputedStyle(e).fontFamily))].slice(0,12)")
        print("  computed font families:", fams)
        print("  fonts loaded:", page.evaluate("() => [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family + ' ' + f.weight).slice(0, 20)"))
        el = [s for s in scripts if "/elementor/" in s]
        print(f"  elementor scripts loaded ({len(el)}):")
        for s in el[:40]:
            print("    " + s)
        if label == "LIVE":
            for i, block in enumerate(page.eval_on_selector_all('script[type="application/ld+json"]', "els => els.map(e => e.textContent)")):
                print(f"  --- JSON-LD block {i+1} ---")
                print("  " + " ".join(block.split())[:6000])
            html = page.content()
            for needle in ("Aam Aadmi", "Ankur-Borwankar-profile-pic-4"):
                at = html.find(needle)
                while at != -1:
                    start = html.rfind("<script", 0, at)
                    print(f"  --- context before '{needle}' at {at} ---")
                    print("  " + " ".join(html[max(0, start-700):start+120].split()))
                    at = html.find(needle, at + 1)
                    if needle == "Ankur-Borwankar-profile-pic-4":
                        break
            import re as _re
            for m in _re.finditer(r'<script[^>]*application/ld\+json[^>]*>', html):
                if "rank-math" in m.group(0):
                    continue
                print(f"  --- non-Rank-Math JSON-LD at {m.start()} ---")
                print("  BEFORE: " + " ".join(html[max(0, m.start()-500):m.start()].split()))
                print("  START: " + " ".join(html[m.start():m.start()+400].split()))
            heads = page.eval_on_selector_all("h1,h2,h3,h4,h5,h6", """els => els.map(e => {
                const w = e.closest('[data-id]');
                const r = e.getBoundingClientRect();
                return e.tagName + ' [' + (w ? w.dataset.id : '-') + ']' + (r.width ? '' : ' (hidden)') + ' ' + e.textContent.trim().slice(0, 60); })""")
            bad = page.eval_on_selector_all("img", """els => els.filter(i => i.naturalWidth && i.clientWidth && i.clientHeight &&
                Math.abs(i.naturalWidth/i.naturalHeight - i.clientWidth/i.clientHeight) > 0.05).map(i => {
                const w = i.closest('[data-id]'); const cs = getComputedStyle(i);
                return (w ? w.dataset.id : '-') + ' natural ' + i.naturalWidth + 'x' + i.naturalHeight + ' shown ' + i.clientWidth + 'x' + i.clientHeight +
                  ' css h=' + cs.height + ' maxh=' + cs.maxHeight + ' fit=' + cs.objectFit + ' attr ' + i.getAttribute('width') + 'x' + i.getAttribute('height') + ' ' + i.currentSrc.split('/').pop(); })""")
            mp = browser.new_page(viewport={"width": 412, "height": 915}, device_scale_factor=1.75, is_mobile=True)
            mp.goto(url, wait_until="networkidle", timeout=90000); mp.mouse.wheel(0, 6000); mp.wait_for_timeout(3000)
            bad += ["(phone) " + x for x in mp.eval_on_selector_all("img", """els => els.filter(i => i.naturalWidth && i.clientWidth && i.clientHeight &&
                Math.abs((i.naturalWidth/i.naturalHeight) / (i.clientWidth/i.clientHeight) - 1) > 0.05).map(i => {
                const w = i.closest('[data-id]'); const cs = getComputedStyle(i);
                return (w ? w.dataset.id : '-') + ' natural ' + i.naturalWidth + 'x' + i.naturalHeight + ' shown ' + i.clientWidth + 'x' + i.clientHeight +
                  ' css w=' + cs.width + ' h=' + cs.height + ' maxw=' + cs.maxWidth + ' ' + i.currentSrc.split('/').pop(); })""")]
            mp.close()
            page.mouse.move(200, 300); page.mouse.move(400, 500); page.wait_for_timeout(8000)
            zs = page.evaluate("""() => [...document.querySelectorAll('[id*=zsiq],[class*=zsiq],[class*=siq-]')].filter(e => {
                const cs = getComputedStyle(e); return cs.position === 'fixed' || e.id === 'zsiq_float'; }).slice(0, 8).map(e => {
                const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
                return (e.tagName + '#' + e.id + '.' + String(e.className).replace(/ +/g, '.')).slice(0, 120) + ' pos=' + cs.position +
                  ' bottom=' + cs.bottom + ' right=' + cs.right + ' inline=' + (e.getAttribute('style') || '').slice(0, 120) + ' box=' + Math.round(r.right) + ',' + Math.round(r.bottom); })""")
            print("  zoho elements:")
            for z in zs:
                print("    " + z)
            print("  stretched images:")
            for b in bad:
                print("    " + b)
            print("  headings in order:")
            for h in heads:
                print("    " + h)
            print("  twitter:card tags:", page.eval_on_selector_all('meta[name="twitter:card"]', "els => els.map(e => e.content)"))
        if label == "COPY":
            h = page.content()
            print("  'wp.ankurborwankar.com' mentions in copy:", h.count("wp.ankurborwankar.com"))
            for extra in ("/robots.txt", "/sitemap_index.xml", "/page-sitemap.xml", "/post-sitemap.xml"):
                r = page.request.get(base + extra)
                print(f"  {extra}: {r.status} {r.headers.get('content-type','')}")
        page.close()
    browser.close()
