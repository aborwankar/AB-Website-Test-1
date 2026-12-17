#!/usr/bin/env python3
"""
Preview: the Subscribe form without Ninja Forms' JavaScript.
Used by check.yml when light_form=yes. Read-only: nothing changes on the site.
Usage: python3 scripts/preview_light_form.py https://site.example/path/
  1. Loads the page as it is, lets Ninja Forms draw the form, and keeps a copy of the drawn form.
  2. Loads the page again with Ninja Forms' scripts (and Backbone, Marionette, Underscore) blocked,
     and puts the kept copy in place, as plain HTML.
  3. Compares the two (script bytes, script time, screenshots) and submits the plain form
     (Web3Forms request mocked) to show it still works.
Screenshots: shot-form-before/after(-mobile).png
"""
import json
import re
import sys
from playwright.sync_api import sync_playwright

url = sys.argv[1]
WIDGET = ".elementor-widget-eael-ninja .elementor-widget-container"
BLOCK = re.compile(r"ninja-forms|/backbone|/marionette|/underscore|wp-util", re.I)
failures = []


def accept_popup(page):
    for _ in range(40):
        btn = page.locator("dialog[open]").get_by_text("Accept", exact=True)
        if btn.count() and btn.first.is_visible():
            btn.first.click()
            page.wait_for_timeout(300)
            return
        page.wait_for_timeout(250)


def metrics(page, cdp):
    m = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
    js = page.evaluate("""() => performance.getEntriesByType('resource')
        .filter(r => r.initiatorType === 'script' || /\\.js(\\?|$)/.test(r.name))
        .map(r => [r.name, r.encodedBodySize || r.transferSize || 0])""")
    return m.get("ScriptDuration", 0), m.get("TaskDuration", 0), js


NF_SIGNS = re.compile(rb"Backbone\.VERSION|Marionette|nfRadio|Backbone\.Radio|Underscore\.js|ninja-forms/assets/js")
KEEP_SIGNS = re.compile(rb"eael|elementorFrontend|EAEL|uc_|unlimited", re.I)
blocked = {}
seen_js = {}


def block_nf(route, blocked):
    """Block Ninja Forms and the libraries only it uses (LiteSpeed renames files, so read them).
    A file that also holds another plugin's code is kept."""
    req = route.request
    if req.resource_type != "script":
        return route.continue_()
    if BLOCK.search(req.url):
        blocked[req.url] = (0, "name")
        return route.abort()
    if "/litespeed/js/" in req.url:
        resp = route.fetch()
        body = resp.body()
        m, keep = NF_SIGNS.search(body), KEEP_SIGNS.search(body)
        seen_js[req.url] = (len(body), m.group(0).decode() if m else "", keep.group(0).decode() if keep else "")
        if m and not keep:
            blocked[req.url] = (len(body), m.group(0).decode(errors="replace"))
            return route.abort()
        return route.fulfill(response=resp, body=body)
    return route.continue_()


def visible_widget(page):
    loc = page.locator(WIDGET)
    for i in range(loc.count()):
        if loc.nth(i).is_visible():
            return loc.nth(i)
    return None


with sync_playwright() as p:
    browser = p.chromium.launch()
    results = {}
    frozen = None
    for label, vp in (("", {"width": 1280, "height": 900}), ("-mobile", {"width": 390, "height": 844})):
        # 1. as it is
        ctx = browser.new_context(viewport=vp)
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        cdp.send("Performance.enable")
        page.goto(url, wait_until="networkidle", timeout=60000)
        accept_popup(page)
        page.wait_for_selector(".nf-form-cont .nf-form-layout form", state="attached", timeout=20000)
        page.wait_for_timeout(1000)
        before = metrics(page, cdp)
        if frozen is None:
            frozen = page.eval_on_selector_all(WIDGET, "els => els.map(e => e.innerHTML)")
            forms = page.eval_on_selector_all(".nf-form-cont", "els => Object.fromEntries(els.map(e => [e.id, e.innerHTML]))")
            import base64 as _b64
            print("FROZEN-FORMS-BEGIN")
            print(_b64.b64encode(json.dumps(forms).encode()).decode())
            print("FROZEN-FORMS-END")
        w = visible_widget(page)
        if w:
            w.scroll_into_view_if_needed()
            w.screenshot(path=f"shot-form-before{label}.png")
        ctx.close()

        # 2. without Ninja Forms' scripts, the kept copy in place
        ctx = browser.new_context(viewport=vp)
        ctx.route("**/*", lambda r: block_nf(r, blocked))
        ctx.add_init_script("""(html => document.addEventListener('DOMContentLoaded', () => {
            document.querySelectorAll(%s).forEach((el, i) => { if (html[i] !== undefined) el.innerHTML = html[i]; });
        }))(%s)""" % (json.dumps(WIDGET), json.dumps(frozen)))
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        cdp.send("Performance.enable")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url, wait_until="networkidle", timeout=60000)
        accept_popup(page)
        page.wait_for_timeout(1000)
        after = metrics(page, cdp)
        w = visible_widget(page)
        if w:
            w.scroll_into_view_if_needed()
            w.screenshot(path=f"shot-form-after{label}.png")
        # 3. submit the plain form (mocked)
        sent = []
        def web3(route):
            sent.append(route.request.post_data or "")
            route.fulfill(status=200, content_type="application/json", body='{"success": true, "message": "mocked"}')
        page.route("https://api.web3forms.com/**", web3)
        if w:
            inputs = w.locator("input.ninja-forms-field:not([type=submit]):not([type=button]):not(.nf-field-hp)")
            for i in range(inputs.count()):
                el = inputs.nth(i)
                el.fill("test@example.com" if (el.get_attribute("type") or "") == "email" else "Test Name")
            w.locator("input[type=submit], input[type=button], button").first.click()
            page.wait_for_timeout(2500)
            msg = w.locator(".nf-response-msg")
            shown = msg.count() and msg.first.is_visible()
            print(f"  plain form{label}: requests sent {len(sent)}; thank-you message shown: {bool(shown)}")
            if not sent or not shown:
                failures.append(f"plain form submit{label}")
        results[label or "desktop"] = (before, after, errors)
        ctx.close()
    browser.close()

for name, (b, a, errs) in results.items():
    bj, aj = sum(x[1] for x in b[2]), sum(x[1] for x in a[2])
    gone = sorted({re.sub(r"\?.*", "", u.split("/")[-1]) for u, _ in b[2]} - {re.sub(r"\?.*", "", u.split("/")[-1]) for u, _ in a[2]})
    print(f"== {name}")
    print(f"  JavaScript files: {len(b[2])} -> {len(a[2])}; bytes {bj/1024:.0f} KB -> {aj/1024:.0f} KB")
    print(f"  script time: {b[0]*1000:.0f} ms -> {a[0]*1000:.0f} ms; all main-thread work: {b[1]*1000:.0f} ms -> {a[1]*1000:.0f} ms")
    print(f"  files no longer loaded: {', '.join(gone)[:600]}")
    print(f"  page errors without Ninja Forms: {errs[:3] if errs else 'none'}")
print("== Script files that hold Ninja Forms or its libraries (blocked in the preview):")
for u, v in blocked.items():
    print(f"  {u.split('/')[-1][:60]}  {v[0]/1024:.0f} KB raw, matched '{v[1]}'" if isinstance(v, tuple) else f"  {u}")
print("== LiteSpeed script files (size, Ninja Forms sign, other plugin sign):")
for u, v in seen_js.items():
    print(f"  {u.split('/')[-1][:44]}  {v[0]/1024:.0f} KB  nf={v[1] or '-'}  other={v[2] or '-'}")
print("Light form preview:", "FAILED " + ", ".join(failures) if failures else "passed")
sys.exit(1 if failures else 0)
