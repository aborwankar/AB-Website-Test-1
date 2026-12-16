#!/usr/bin/env python3
"""
Headless test of a disclaimer popup (e.g. the Disclaimer Popup plugin on borwankarlaw.com).
Used by check.yml when disclaimer=yes. Read-only: it only visits pages and clicks the popup.
Usage: python3 scripts/check_disclaimer.py https://site.example/path/ [accept-text] [decline-text]
Checks, each in a fresh browser (no cookies):
  1. the popup shows on the first visit and blocks clicks on the page behind it
  2. Accept closes it, and it stays closed on another page of the site
  3. Decline takes the visitor off the site
  and that no console errors come from the site's own pages.
Exits 1 if any check fails.
"""
import base64
import os
import re
import sys
from urllib.parse import urljoin, urlparse
from playwright.sync_api import sync_playwright

url = sys.argv[1]
accept_text = sys.argv[2] if len(sys.argv) > 2 else "Accept"
decline_text = sys.argv[3] if len(sys.argv) > 3 else "Decline"
host = urlparse(url).hostname
failures = []


def check(ok, msg):
    print(("  PASS " if ok else "  FAIL ") + msg)
    if not ok:
        failures.append(msg)


def button(page, text, timeout=10000):
    """The visible element whose own text is exactly `text` (button, link or span)."""
    loc = page.get_by_text(re.compile(rf"^\s*{re.escape(text)}\s*$", re.I))
    try:
        loc.first.wait_for(state="visible", timeout=timeout)
    except Exception:
        return None
    for i in range(loc.count()):
        if loc.nth(i).is_visible():
            return loc.nth(i)
    return None


INJECT = os.environ.get("DISCLAIMER_INJECT", "")
INJECT_HTML = open(INJECT, encoding="utf-8").read() if INJECT else ""
INLINE_SCRIPT_RE = re.compile(r"<script\b[^>]*>.*?</script>", re.S | re.I)


def _plugin_script(tag):
    """True for an inline or data: script that belongs to the old Disclaimer Popup plugin."""
    if "wpdp" in tag or "wp-disclaimer-popup" in tag:
        return True
    m = re.search(r'src="data:[^;"]+;base64,([^"]+)"', tag)
    if m:
        try:
            js = base64.b64decode(m.group(1)).decode("utf-8", "replace")
            return "wpdp" in js or "wp-disclaimer-popup" in js
        except Exception:
            return False
    return False


def _route(route):
    """Preview mode: pages as they will be once the plugin is off and the new popup snippet is on."""
    req = route.request
    if urlparse(req.url).hostname != host or req.resource_type not in ("document", "script"):
        return route.continue_()
    resp = route.fetch()
    body = resp.text()
    if req.resource_type == "script":
        if "wpdp" in body or "wp-disclaimer-popup" in body:
            return route.fulfill(response=resp, body="/* old disclaimer plugin script removed for preview */")
        return route.fulfill(response=resp, body=body)
    body = INLINE_SCRIPT_RE.sub(lambda m: "" if _plugin_script(m.group(0)) else m.group(0), body)
    i = body.lower().rfind("</body>")
    extra = '<style>#wp-disclaimer-popup{display:none!important}</style>' + INJECT_HTML
    body = body[:i] + extra + body[i:] if i >= 0 else body + extra
    return route.fulfill(response=resp, body=body)


def new_page(browser, errors, viewport=None):
    ctx = browser.new_context(viewport=viewport or {"width": 1280, "height": 900})
    if INJECT_HTML:
        ctx.route("**/*", _route)
    page = ctx.new_page()
    def on_console(m):
        src = (m.location or {}).get("url", "") or page.url
        if m.type == "error" and urlparse(src).hostname in (host, None, ""):
            errors.append(f"{m.text[:200]} ({src})")
    page.on("console", on_console)
    page.on("pageerror", lambda e: errors.append(f"PAGE ERROR: {e}") if urlparse(page.url).hostname == host else None)
    return ctx, page


def inner_link(page):
    """Another page of the same site, from the visible links."""
    here = page.url.split("#")[0].rstrip("/")
    for a in page.query_selector_all("a[href]"):
        href = urljoin(page.url, a.get_attribute("href") or "")
        p = urlparse(href)
        if p.hostname == host and p.scheme.startswith("http") and href.split("#")[0].rstrip("/") != here \
                and not re.search(r"\.(xml|pdf|jpe?g|png|webp|zip)$|disclaimer-decline|wp-admin|mailto:|tel:", href, re.I):
            return href
    return None


errors = []
with sync_playwright() as pw:
    browser = pw.chromium.launch()

    print(f"Disclaimer test on {url}")
    # 1. Shows on first visit and blocks the page
    ctx, page = new_page(browser, errors)
    page.goto(url, wait_until="load", timeout=60000)
    acc = button(page, accept_text)
    if INJECT_HTML:
        print("    preview:", page.evaluate("""() => { const d = document.getElementById('pi-disclaimer');
            if (!d) return 'dialog NOT in page';
            const cs = getComputedStyle(d), r = d.getBoundingClientRect(), b = document.getElementById('pi-disclaimer-accept');
            const bs = b ? getComputedStyle(b) : null, br = b ? b.getBoundingClientRect() : null;
            return 'open=' + d.open + ' display=' + cs.display + ' vis=' + cs.visibility + ' op=' + cs.opacity + ' pos=' + cs.position
              + ' rect=' + [r.x, r.y, r.width, r.height].map(Math.round) + ' z=' + cs.zIndex
              + ' | button display=' + (bs && bs.display) + ' vis=' + (bs && bs.visibility) + ' rect=' + (br && [br.x, br.y, br.width, br.height].map(Math.round))
              + ' text=' + (b && JSON.stringify(b.innerText)); }"""))
        page.screenshot(path="shot-popup-debug.png")
    check(acc is not None, f"popup with '{accept_text}' shows on the first visit")
    if os.environ.get("DISCLAIMER_SHOTS") and acc is not None:
        page.wait_for_timeout(800)
        page.screenshot(path="shot-popup-desktop.png")
        mctx, mpage = new_page(browser, [], {"width": 390, "height": 844})
        mpage.goto(url, wait_until="load", timeout=60000)
        if button(mpage, accept_text) is not None:
            mpage.wait_for_timeout(800)
            mpage.screenshot(path="shot-popup-mobile.png")
        mctx.close()
    # Which element is on top at the centre of each visible page link (outside the popup)?
    probe = acc.evaluate("""acc => {
      let root = acc, n = acc;
      while (n && n !== document.body) { if (getComputedStyle(n).position === 'fixed') root = n; n = n.parentElement; }
      const out = [];
      for (const a of document.querySelectorAll('a[href]')) {
        if (root.contains(a)) continue;
        const r = a.getBoundingClientRect();
        if (r.width < 2 || r.height < 2 || r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) continue;
        const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        out.push({href: a.getAttribute('href'), blocked: !(top && (top === a || a.contains(top))),
                  top: top ? top.tagName + '.' + String(top.className).slice(0, 40) : null});
        if (out.length >= 5) break;
      }
      return {root: root.tagName + '.' + String(root.className).slice(0, 60), links: out};
    }""") if acc is not None else {"root": None, "links": []}
    print(f"    popup root: {probe['root']}")
    for l in probe["links"]:
        print(f"    link {l['href'][:60]}: {'covered by ' + str(l['top']) if l['blocked'] else 'CLICKABLE'}")
    blocked = bool(probe["links"]) and all(l["blocked"] for l in probe["links"])
    check(blocked is True, "links behind the popup can't be clicked")

    # 2. Accept closes it and it stays closed on another page
    if acc is not None:
        acc.click()
        page.wait_for_timeout(1500)
        check(button(page, accept_text, timeout=1000) is None, f"'{accept_text}' closes the popup")
        nxt = inner_link(page)
        if nxt:
            page.goto(nxt, wait_until="load", timeout=60000)
            page.wait_for_timeout(3000)
            check(button(page, accept_text, timeout=1000) is None, f"popup stays closed on {urlparse(nxt).path}")
        else:
            check(False, "found another page of the site to open after Accept")
    ctx.close()

    # 3. Decline leaves the site
    ctx, page = new_page(browser, errors)
    page.goto(url, wait_until="load", timeout=60000)
    dec = button(page, decline_text)
    check(dec is not None, f"popup has '{decline_text}'")
    if dec is not None:
        try:
            with page.expect_navigation(timeout=20000):
                dec.click()
        except Exception:
            pass
        page.wait_for_timeout(2000)
        check(urlparse(page.url).hostname != host, f"'{decline_text}' leaves the site (now at {page.url[:80]})")
    ctx.close()
    browser.close()

check(not errors, f"no console errors on the site's pages ({len(errors)})")
for e in errors:
    print("    " + e)
print("Disclaimer test:", "FAILED" if failures else "passed")
sys.exit(1 if failures else 0)
