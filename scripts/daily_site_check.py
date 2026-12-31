#!/usr/bin/env python3
"""Daily check of one public site, run by .github/workflows/daily-site-check.yml.

  python3 scripts/daily_site_check.py check <site> <result.json>
      Opens every page in the site's sitemap at phone, tablet and desktop width (Chromium), and on a phone
      in WebKit (Safari's engine). Read-only: a form's send is answered here and never leaves the browser.
  python3 scripts/daily_site_check.py report <results-folder> <old-status.json> <new-status.json>
      Adds the day's results to status.json (last 8 days), and prints for each site: pass, fail, or still
      (the same faults as the day before).

status.json is public: it holds dates, pass or fail, speed scores and short fault lines, nothing else.
"""
import concurrent.futures
import datetime
import json
import multiprocessing
import os
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SITES = {
    # forms: pages with an enquiry form. disclaimer: a popup that must show on the first visit.
    "borwankarlaw": {"disclaimer": True, "forms": []},
    "prenupindia": {"disclaimer": True, "forms": ["/contact/"]},
    "dictummedia": {"disclaimer": False, "forms": ["/contact/"]},
    "ankurborwankar": {"disclaimer": False, "forms": []},
    # forms: none, because their forms send to the readers' service and would really be sent.
    "indusdictum": {"disclaimer": False, "forms": [], "menu": False},
    # sample: browser checks open every other page but only the newest articles (there are about 1,700)
    "dictumnews": {"disclaimer": False, "forms": [], "sample": 40, "menu": False},
}
WIDTHS = {"phone": (390, 844), "tablet": (820, 1180), "desktop": (1440, 900)}
UA = "Mozilla/5.0 (compatible; DailySiteCheck/1.0)"
KEEP_DAYS = 8
SPEED_DROP = 15          # points below the median of the earlier days, on two days running


def get(url, method="GET"):
    req = urllib.request.Request(urllib.parse.quote(url, safe=":/?&=%#@+,;~!$'()*[]"), method=method,
                                 headers={"User-Agent": UA})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, dict((k.lower(), v) for k, v in r.headers.items()), r.read(), r.geturl()
        except urllib.error.HTTPError as e:
            if e.code < 500:
                return e.code, {}, b"", url
            last = e.code
        except Exception:
            last = 0
        time.sleep(2 * (attempt + 1))
    return last, {}, b"", url


def path_of(url):
    return urllib.parse.urlsplit(url).path or "/"


def sitemap_pages(base):
    todo, pages, seen = [base + "/sitemap_index.xml"], [], set()
    while todo:
        u = todo.pop()
        if u in seen:
            continue
        seen.add(u)
        status, _, body, _ = get(u)
        if status != 200:
            raise RuntimeError(f"sitemap {path_of(u)} answered {status}")
        locs = [l.strip().replace("&amp;", "&") for l in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</loc>",
                                                                    body.decode("utf-8", "replace"))]
        for l in locs:
            (todo if path_of(l).endswith(".xml") else pages).append(l)
    host = urllib.parse.urlsplit(base).hostname
    return sorted({p for p in pages if urllib.parse.urlsplit(p).hostname == host} | {base + "/"})


# ---------- checks without a browser ----------

def check_http(base, pages, bad):
    """Every page answers 200 with a title, and no link on them leads to a missing page."""
    host = urllib.parse.urlsplit(base).hostname
    links = {}
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for url, (status, _, body, _) in zip(pages, pool.map(get, pages)):
            html = body.decode("utf-8", "replace")
            if status != 200:
                bad(f"{path_of(url)} answered {status}")
                continue
            if not re.search(r"<title[^>]*>\s*\S", html):
                bad(f"{path_of(url)} has no title")
            for href in re.findall(r"""<a\b[^>]*?\shref=["']([^"'#]+)""", html, re.I):
                u = urllib.parse.urlsplit(urllib.parse.urljoin(url, href.replace("&amp;", "&").replace("&#038;", "&")))
                if u.scheme in ("http", "https") and u.hostname == host and not u.path.startswith("/cdn-cgi/"):
                    links.setdefault(f"https://{host}{u.path or '/'}", path_of(url))
        todo = sorted(set(links) - set(pages))
        for url, (status, _, _, _) in zip(todo, pool.map(get, todo)):
            if status == 404 or status >= 500:
                bad(f"link to {path_of(url)} on {links[url]} answers {status}")


def check_caching(base, bad):
    """Files under the folders that _headers covers must carry a cache time of at least 30 days."""
    _, _, body, _ = get(base + "/")
    html = body.decode("utf-8", "replace")
    want = {"styles": r"/(?:assets-css|wp-content/(?:plugins|themes)|wp-includes)/[^\"'\s)]+?\.css",
            "scripts": r"/(?:wp-content/(?:plugins|themes)|wp-includes)/[^\"'\s)]+?\.js",
            "images": r"/wp-content/uploads/(?!elementor/css/)[^\"'\s),]+?\.(?:avif|webp|jpe?g|png|svg)"}
    for name, pattern in want.items():
        m = re.search(pattern, html)
        if not m:
            continue
        status, headers, _, _ = get(base + m.group(0))
        age = re.search(r"max-age=(\d+)", headers.get("cache-control", ""))
        if status != 200:
            bad(f"{m.group(0)[:80]} answered {status}")
        elif not age or int(age.group(1)) < 2592000:
            bad(f"caching: {name} lost their 30-day cache time")


def check_certificate(host, bad):
    with socket.create_connection((host, 443), timeout=20) as s:
        with ssl.create_default_context().wrap_socket(s, server_hostname=host) as t:
            left = (ssl.cert_time_to_seconds(t.getpeercert()["notAfter"]) - time.time()) / 86400
    if left < 14:
        bad(f"certificate runs out in {int(left)} days")


# ---------- checks in a browser ----------

SCROLL_JS = """async () => {
  for (let y = 0; y < document.body.scrollHeight; y += innerHeight) { scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); }
  scrollTo(0, 0);
}"""
LOOK_JS = """() => {
  const seen = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const d = document.documentElement, of = e => getComputedStyle(e).overflowX, stop = ['hidden', 'clip'];
  // Can a visitor really move the page sideways? Not when the page cuts off what sticks out.
  const cut = stop.includes(of(d)) || (of(d) === 'visible' && stop.includes(of(document.body)));
  // Headers here are often fixed or absolute, so their own box has no height: look for what they hold
  const links = [...document.querySelectorAll('a')].filter(seen).map(e => e.getBoundingClientRect());
  return {
    wide: cut ? 0 : d.scrollWidth - d.clientWidth,
    broken: [...document.images].filter(i => i.complete && i.currentSrc && !i.naturalWidth && seen(i)).map(i => i.currentSrc),
    heading: [...document.querySelectorAll('h1, h2')].some(seen),
    header: links.some(r => r.top < 160), footer: links.some(r => r.bottom > d.scrollHeight - 700),
    unstyled: document.styleSheets.length === 0,
  };
}"""
LINKS_JS = """() => [...document.querySelectorAll('header a, #masthead a, nav a, .elementskit-menu-container a, #mobile-drawer a')]
  .filter(a => { const r = a.getBoundingClientRect(), s = getComputedStyle(a);
    return r.width > 0 && r.height > 0 && r.left >= 0 && r.left < innerWidth && r.top < innerHeight && s.visibility !== 'hidden'; }).length"""
TOGGLES = (".elementskit-menu-hamburger, .hfe-nav-menu__toggle, .hfe-flyout-trigger, .menu-toggle-open, "
           ".elementor-menu-toggle, button[aria-label*='menu' i], [role=button][aria-label*='menu' i]")


def exact(page, text):
    loc = page.get_by_text(re.compile(rf"^\s*{text}\s*$", re.I))
    return next((loc.nth(i) for i in range(loc.count()) if loc.nth(i).is_visible()), None)


def look_at_pages(browser, engine, device, base, pages, bad):
    size = WIDTHS[device]
    ctx = browser.new_context(viewport={"width": size[0], "height": size[1]}, device_scale_factor=1,
                              has_touch=device != "desktop")
    host = urllib.parse.urlsplit(base).hostname
    for url in pages:
        where = f"{path_of(url)} ({device}, {engine})"
        problems = []
        for attempt in (1, 2):                        # once more before calling it a fault
            problems, errors = [], []
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e).split("\n")[0][:90]))
            page.on("response", lambda r: errors.append(f"file {path_of(r.url)[:70]} answered {r.status}")
                    if r.status >= 400 and urllib.parse.urlsplit(r.url).hostname == host
                    and not path_of(r.url).startswith("/cdn-cgi/") else None)
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=45000)
                try:                                  # a slow video or advert from elsewhere is not the site's fault
                    page.wait_for_load_state("load", timeout=15000)
                except Exception:
                    pass
                page.evaluate(SCROLL_JS)
                page.wait_for_timeout(500)
                r = page.evaluate(LOOK_JS)
                if r["unstyled"]:
                    problems.append("has no styles")
                if r["wide"] > 2:
                    problems.append(f"scrolls sideways by {r['wide']} px")
                problems += [f"broken image {path_of(b)[-60:]}" for b in r["broken"][:3]]
                problems += [f"no {k}" for k in ("heading", "header", "footer") if not r[k]]
                problems += sorted(set(errors))[:3]
            except Exception as e:
                problems.append(f"did not load: {str(e).splitlines()[0][:70]}")
            page.close()
            if not problems:
                break
            time.sleep(5)
        for p in problems:
            bad(f"{where}: {p}")
    ctx.close()


def device_pass(job):
    """One engine at one width, in a process of its own, so the four passes run side by side."""
    engine, device, base, pages = job
    found = []
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = (p.webkit if engine == "Safari" else p.chromium).launch()
            look_at_pages(browser, engine, device, base, pages, found.append)
            browser.close()
    except Exception as e:
        found.append(f"{device}, {engine}: the check stopped: {str(e).splitlines()[0][:80]}")
    return found


def check_disclaimer(browser, base, bad):
    """First visit: the popup shows, offers Accept and Decline, and covers the page. Returns a visitor who accepted."""
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    page.goto(base + "/", wait_until="load", timeout=45000)
    page.wait_for_timeout(4000)
    accept, decline = exact(page, "Accept"), exact(page, "Decline")
    if not accept or not decline:
        bad("the disclaimer did not show on a first visit")
        return ctx
    link = page.evaluate("""() => { const e = document.elementFromPoint(innerWidth / 2, innerHeight - 5);
        return !!(e && e.closest('header, main, #content, .elementor')) && !e.closest('[class*=disclaimer], [id*=disclaimer], [class*=wpdp], [role=dialog]'); }""")
    if link:
        bad("the disclaimer does not cover the page behind it")
    accept.click()
    page.wait_for_timeout(1500)
    if exact(page, "Decline"):
        bad("the disclaimer did not close")
    page.close()
    return ctx


def check_menu(ctx, device, base, bad):
    page = ctx.new_page()
    page.set_viewport_size({"width": WIDTHS[device][0], "height": WIDTHS[device][1]})
    page.goto(base + "/", wait_until="load", timeout=45000)
    page.wait_for_timeout(1500)
    before = page.evaluate(LINKS_JS)
    if device == "desktop":
        if before < 3:
            bad("the desktop menu is missing")
    else:
        page.mouse.move(100, 300)                     # scripts that wait for a first touch
        page.wait_for_timeout(500)
        btn = next((b for b in page.query_selector_all(TOGGLES) if b.is_visible()), None)
        if not btn:
            bad("the phone menu button is missing")
        else:
            btn.click(timeout=5000)
            page.wait_for_timeout(1500)
            if page.evaluate(LINKS_JS) < before + 3:
                bad("the phone menu does not open")
    page.close()


def check_form(ctx, url, bad):
    """Fill the form and press Send. The request is answered here, so nothing is really sent."""
    page, sent = ctx.new_page(), []

    def answer(route):
        sent.append(route.request.url)
        route.fulfill(status=200, content_type="application/json", headers={"Access-Control-Allow-Origin": "*"},
                      body='{"success": true, "message": "checked"}')
    page.route("https://api.web3forms.com/**", answer)
    page.goto(url, wait_until="load", timeout=45000)
    page.mouse.move(100, 300)
    page.wait_for_timeout(3000)
    form = next((f for f in page.query_selector_all(".nf-form-cont, form") if f.is_visible() and f.query_selector("textarea")), None)
    if not form:
        bad(f"no enquiry form on {path_of(url)}")
        return page.close()
    for el in form.query_selector_all("input, textarea, select"):
        kind = (el.get_attribute("type") or "").lower()
        if kind in ("hidden", "submit", "button") or not el.is_visible():
            continue
        tag = el.evaluate("e => e.tagName")
        try:
            if tag == "SELECT":
                el.select_option(index=1)
            elif kind in ("checkbox", "radio"):
                el.check(force=True)
            else:
                el.fill({"email": "check@example.com", "tel": "9999999999", "number": "1"}.get(kind, "Daily check"))
        except Exception:
            pass                                      # the send below shows whether it mattered
    button = next((b for b in form.query_selector_all("input[type=submit], button[type=submit], .submit-wrap input, input[type=button]")
                   if b.is_visible()), None)
    if not button:
        bad(f"no send button on {path_of(url)}")
    else:
        button.click(timeout=5000)
        page.wait_for_timeout(3000)
        if not sent:
            bad(f"the form on {path_of(url)} does not send")
    page.close()


def check(site, out):
    base, faults = f"https://{site}.com", []

    def bad(msg):
        if msg not in faults:
            faults.append(msg)
            print("  FAIL", msg, flush=True)

    def step(name, fn, *a):
        print(name, flush=True)
        try:
            return fn(*a)
        except Exception as e:
            bad(f"{name}: {str(e).splitlines()[0][:90] if str(e) else type(e).__name__}")

    pages = step("sitemap", sitemap_pages, base) or [base + "/"]
    print(f"{site}: {len(pages)} pages")
    step("pages and links", check_http, base, pages, bad)
    step("caching", check_caching, base, bad)
    step("certificate", check_certificate, f"{site}.com", bad)
    print("pages on phone, tablet and desktop", flush=True)
    shown, n = pages, SITES[site].get("sample")
    if n:
        dated = [u for u in pages if re.match(r"/\d{4}/\d\d/\d\d/", path_of(u))]
        shown = sorted(set(pages) - set(dated)) + sorted(dated, key=path_of, reverse=True)[:n]
    jobs = [("Chrome", d, base, shown) for d in WIDTHS] + [("Safari", "phone", base, shown)]
    with multiprocessing.get_context("spawn").Pool(len(jobs)) as pool:
        for found in pool.imap(device_pass, jobs):
            for f in found:
                bad(f)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        chromium = p.chromium.launch()
        ctx = step("disclaimer", check_disclaimer, chromium, base, bad) if SITES[site]["disclaimer"] else None
        ctx = ctx or chromium.new_context()
        # menu: False for the sites whose own themes have no menu of the kind this looks for
        for device in ("phone", "desktop") if SITES[site].get("menu", True) else ():
            step(f"{device} menu", check_menu, ctx, device, base, bad)
        for path in SITES[site]["forms"]:
            step(f"form {path}", check_form, ctx, base + path, bad)
        chromium.close()
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    json.dump({"site": site, "pages": len(pages), "faults": faults}, open(out, "w"))
    print(f"{site}: {'PASS' if not faults else str(len(faults)) + ' faults'}")


# ---------- the day's report ----------

def median(v):
    v = sorted(v)
    return v[len(v) // 2] if v else None


def report(folder, old, new):
    try:
        days = json.load(open(old))["days"]
    except (OSError, ValueError, KeyError, TypeError):
        days = []
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")
    days = [d for d in days if d["date"] != today]
    entry = {"date": today, "sites": {}}
    for site in SITES:
        try:
            r = json.load(open(os.path.join(folder, f"{site}.json")))
        except (OSError, ValueError):
            r = {"faults": ["the check itself did not finish"], "pages": 0}
        try:
            speed = int(open(os.path.join(folder, f"{site}.speed")).read())
        except (OSError, ValueError):
            speed = None
        faults = list(r["faults"])
        past = [d["sites"][site]["speed"] for d in days if d["sites"].get(site, {}).get("speed")]
        slow = lambda s, usual: s is not None and len(usual) >= 3 and s <= median(usual) - SPEED_DROP
        if slow(speed, past[:-1]) and slow(past[-1], past[:-1]):
            faults.append(f"phone speed score {speed}, usually about {median(past[:-1])}")
        short = [f[:110] for f in faults[:3]] + ([f"and {len(faults) - 3} more"] if len(faults) > 3 else [])
        entry["sites"][site] = {"pass": not faults, "pages": r["pages"], "speed": speed, **({"faults": short} if short else {})}
        known = days[-1]["sites"].get(site, {}).get("faults") if days else None
        # "still": the same faults as the day before, so nobody needs another e-mail
        print(f"{site}\t{'pass' if not faults else 'still' if short == known else 'fail'}\t{'; '.join(short)}")
    days = (days + [entry])[-KEEP_DAYS:]
    json.dump({"note": "speed = Lighthouse phone score on GitHub's servers; it reads lower than pagespeed.web.dev. Compare it only with itself.",
               "updated": today, "days": days}, open(new, "w"), separators=(",", ":"))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "check" and sys.argv[2] in SITES:
        check(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 5 and sys.argv[1] == "report":
        report(*sys.argv[2:5])
    else:
        sys.exit(__doc__)
