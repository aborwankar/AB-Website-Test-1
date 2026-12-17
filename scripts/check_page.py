#!/usr/bin/env python3
"""
Compare a page on the live WordPress site with the same page on the static copy:
drop caps rendered, failed requests and console errors. Used by check.yml.
Usage: python3 scripts/check_page.py https://live.example /path/ https://copy.pages.dev [leak-host]
On the copy it also tests any Ninja Forms form (Web3Forms handler): mocked unless REAL_SUBMIT=yes.
"""
import json
import os
import sys
from playwright.sync_api import sync_playwright

live, path, copy = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3].rstrip("/")
leak = sys.argv[4] if len(sys.argv) > 4 else "wp.ankurborwankar.com"
real_submit = os.environ.get("REAL_SUBMIT", "no").lower() == "yes"


def test_form(page):
    """Fill the visible Ninja Forms form and submit it through the Web3Forms handler."""
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "wordpress")
    snippet = os.path.join(here, os.environ.get("SITE", ""), "web3forms-snippet.html")   # this site's own copy
    if not os.path.exists(snippet):
        snippet = os.path.join(here, "dictummedia", "web3forms-snippet.html")
    # A disclaimer popup covers the form: accept it first (the old Magnific plugin popup,
    # or the light <dialog> popup that replaced it on prenupindia.com)
    # The light popup loads its file after the page, so give it a few seconds to appear.
    acc = page.locator(".mfp-wrap, dialog[open]").get_by_text("Accept", exact=True)
    for _ in range(20):
        if acc.count() and acc.first.is_visible():
            acc.first.click()
            page.wait_for_timeout(800)
            print("  form test: accepted the disclaimer popup first")
            break
        page.wait_for_timeout(250)
    if page.query_selector(".nf-form-cont") and not page.evaluate("() => !!window.dmStaticForms") and os.path.exists(snippet):
        import re as _re
        body = _re.search(r"<script>(.*?)</script>", open(snippet, encoding="utf-8").read(), _re.S).group(1)
        page.add_script_tag(content=body.replace("PASTE-WEB3FORMS-ACCESS-KEY", os.environ.get("W3F_KEY", "test-key")))
        print(f"  form test: handler not on the page yet -> injected {os.path.relpath(snippet, os.path.join(here, '..'))}")
    conts = [c for c in page.query_selector_all(".nf-form-cont") if c.is_visible()]
    print(f"  form test: {len(page.query_selector_all('.nf-form-cont'))} Ninja Forms forms, {len(conts)} visible;",
          "handler ready =", page.evaluate("() => !!window.dmStaticForms"),
          "| nfForms:", page.evaluate("() => (window.nfForms||[]).map(f => f.id + ':' + (f.fields||[]).map(x => x.id + '/' + x.type + (x.required ? '*' : '')).join(','))"))
    if not conts:
        return
    form = conts[0]
    form.scroll_into_view_if_needed()
    print("  form markup:", form.evaluate("""c => [...c.querySelectorAll('input,textarea,select,button')].map(e =>
        e.tagName + '[type=' + e.type + ' id=' + e.id + ' class=' + e.className + ' req=' + e.required + ' aria-req=' + e.getAttribute('aria-required') +
        ' ph=' + (e.placeholder||'') + ' val=' + (e.value||'').slice(0,20) + ' vis=' + !!e.offsetParent + ' wrap=' + ((e.closest('[class*=-wrap]')||{}).className||'') + ']').join(' | ')"""))
    sent = []
    def handle(route):
        sent.append(route.request.post_data or "")
        if real_submit:
            route.continue_()
        else:
            route.fulfill(status=200, content_type="application/json",
                          body=json.dumps({"success": True, "message": "mocked"}))
    page.route("https://api.web3forms.com/**", handle)
    def on_resp(r):
        if "api.web3forms.com" in r.url:
            try:
                body = r.text()[:300]
            except Exception:
                body = "(no body)"
            print(f"  form test: Web3Forms answered HTTP {r.status}: {body}")
    page.on("response", on_resp)
    page.on("console", lambda m: print("  console:", m.text[:200]) if "web3forms" in m.text.lower() or m.type == "error" else None)
    sel = ".submit-wrap input, .submit-container input, input[type=submit], button[type=submit], input[type=button]"
    btn = form.query_selector(sel)
    if not btn:
        print("  form test: no submit button found")
        return
    try:
        btn.click(timeout=5000)                      # 1) empty submit: errors, nothing sent
        page.wait_for_timeout(800)
        errs = form.evaluate("c => [...c.querySelectorAll('.nf-error-msg')].filter(e => e.offsetParent).map(e => e.textContent.trim()).slice(0,6)")
        print(f"  form test: empty submit -> errors shown {errs}, requests sent {len(sent)}")
        for el in form.query_selector_all(".nf-field-element input, .nf-field-element textarea"):
            t = (el.get_attribute("type") or "text").lower()
            if t in ("button", "submit", "hidden") or not el.is_visible():
                continue
            ph = (el.get_attribute("placeholder") or "").lower()
            val = ("test@example.com" if t == "email" or "email" in ph else
                   "+91 90000 00000" if t == "tel" or "phone" in ph else
                   "Automated test from the static copy, please ignore." if el.evaluate("e => e.tagName") == "TEXTAREA" else
                   "Static Copy Test")
            if t == "email" or "email" in ph:
                val = os.environ.get("TEST_EMAIL", "contact@dictummedia.com")
            el.fill(val)
        form.query_selector(sel).click(timeout=5000)  # 2) filled submit (Ninja Forms re-renders the button)
        page.wait_for_timeout(3000 if real_submit else 1500)
    except Exception as e:
        print("  form test: ERROR", str(e).splitlines()[0][:200])
    print(f"  form test: filled submit -> requests sent {len(sent)} ({'REAL' if real_submit else 'mocked'})")
    for b in sent[:1]:
        try:
            d = json.loads(b); d["access_key"] = (d.get("access_key") or "")[:6] + "..."
            print("    payload:", json.dumps(d)[:600])
        except ValueError:
            print("    payload:", b[:300])
    print("  form test: response", form.evaluate("c => [...c.querySelectorAll('.nf-response-msg')].map(e => (e.offsetParent ? 'visible: ' : 'hidden: ') + e.textContent.trim())"),
          "| form hidden:", form.evaluate("c => { const f = c.querySelector('.nf-form-layout'); return f ? !f.offsetParent : null }"))
    form.screenshot(path="shot-form.png")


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
            print(f"  '{leak}' mentions in copy:", h.count(leak))
            print("  static-export marker:", 'name="static-export"' in h)
            page.mouse.move(200, 300); page.mouse.wheel(0, 400); page.mouse.move(400, 500); page.wait_for_timeout(10000)
            print("  zoho on copy:", page.evaluate("""() => ({widget: !!document.getElementById('zsiq_float'),
                salesiq: !!(window.$zoho && $zoho.salesiq && $zoho.salesiq.floatwindow),
                scripts: [...document.scripts].filter(s => /zoho/i.test(s.src)).length})"""))
            test_form(page)
            for extra in ("/robots.txt", "/sitemap_index.xml", "/page-sitemap.xml", "/post-sitemap.xml"):
                r = page.request.get(base + extra)
                print(f"  {extra}: {r.status} {r.headers.get('content-type','')}")
        page.close()
    browser.close()
