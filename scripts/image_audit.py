"""Crawl every URL in the site's sitemaps and record each image a visitor downloads.

Usage: python3 image_audit.py https://ankurborwankar.com
Writes image-audit.json (one row per image URL, merged across pages and devices).
"""
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET

from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/")
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 image-audit"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def sitemap_urls():
    urls, todo, seen = [], [BASE + "/sitemap_index.xml"], set()
    while todo:
        sm = todo.pop()
        if sm in seen:
            continue
        seen.add(sm)
        try:
            root = ET.fromstring(fetch(sm))
        except Exception as e:  # noqa: BLE001
            print("sitemap failed", sm, e)
            continue
        for loc in root.findall(".//s:sitemap/s:loc", NS):
            todo.append(loc.text.strip())
        for loc in root.findall(".//s:url/s:loc", NS):
            urls.append(loc.text.strip())
    return sorted(set(urls))


COLLECT = r"""
async () => {
  const out = [];
  const abs = u => { try { return new URL(u, location.href).href } catch(e) { return u } };
  for (const img of document.images) {
    const r = img.getBoundingClientRect();
    if (!img.currentSrc) continue;
    out.push({url: abs(img.currentSrc), kind: 'img', rw: Math.round(r.width), rh: Math.round(r.height),
              nw: img.naturalWidth, nh: img.naturalHeight, alt: img.getAttribute('alt'),
              visible: r.width > 0 && r.height > 0});
  }
  for (const el of document.querySelectorAll('*')) {
    for (const pseudo of [null, '::before', '::after']) {
      const bg = getComputedStyle(el, pseudo).backgroundImage;
      if (!bg || bg === 'none') continue;
      const m = [...bg.matchAll(/url\(["']?([^"')]+)["']?\)/g)];
      if (!m.length) continue;
      const r = el.getBoundingClientRect();
      for (const x of m) out.push({url: abs(x[1]), kind: 'background', rw: Math.round(r.width), rh: Math.round(r.height),
                                    visible: r.width > 0 && r.height > 0 && getComputedStyle(el).display !== 'none'});
    }
  }
  const bgs = [...new Set(out.filter(o => o.kind === 'background').map(o => o.url))];
  const dims = {};
  await Promise.all(bgs.map(u => new Promise(res => {
    const im = new Image(); im.onload = () => { dims[u] = [im.naturalWidth, im.naturalHeight]; res(); };
    im.onerror = () => res(); im.src = u; setTimeout(res, 5000);
  })));
  for (const o of out) if (o.kind === 'background' && dims[o.url]) { o.nw = dims[o.url][0]; o.nh = dims[o.url][1]; }
  return {elements: out, resources: {}};
}
"""

IMG_RE = re.compile(r"\.(avif|webp|png|jpe?g|gif|svg)(\?|$)", re.I)


def main():
    pages = sitemap_urls()
    print(f"{len(pages)} pages in sitemaps")
    merged = {}
    devices = {
        "phone": dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True),
        "desktop": dict(viewport={"width": 1366, "height": 900}, device_scale_factor=1),
    }
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for dname, opts in devices.items():
            ctx = browser.new_context(**opts)
            page = ctx.new_page()
            sizes = {}

            def on_response(resp, sizes=sizes):
                u = resp.url
                if IMG_RE.search(u) or resp.request.resource_type == "image":
                    try:
                        sizes[u] = len(resp.body())
                    except Exception:  # noqa: BLE001
                        pass

            page.on("response", on_response)
            for url in pages:
                try:
                    page.goto(url, wait_until="networkidle", timeout=60000)
                    for y in range(0, 30000, 600):
                        page.evaluate(f"window.scrollTo(0,{y})")
                        page.wait_for_timeout(120)
                        if page.evaluate("window.scrollY + innerHeight >= document.body.scrollHeight"):
                            break
                    page.wait_for_timeout(1500)
                    loaded = set(sizes)
                    data = page.evaluate(COLLECT)
                except Exception as e:  # noqa: BLE001
                    print("page failed", dname, url, e)
                    continue
                path = url.replace(BASE, "") or "/"
                for el in data["elements"]:
                    u = el["url"]
                    if u.startswith("data:"):
                        continue
                    downloaded = u in loaded
                    if not downloaded and not el.get("visible"):
                        continue
                    row = merged.setdefault(u, {"url": u, "bytes": 0, "nw": 0, "nh": 0, "pages": set(),
                                                "kinds": set(), "devices": set(), "max_css_w": {}, "alt": None})
                    row["bytes"] = max(row["bytes"], sizes.get(u, 0))
                    row["nw"] = max(row["nw"], el.get("nw") or 0)
                    row["nh"] = max(row["nh"], el.get("nh") or 0)
                    row["pages"].add(path)
                    row["kinds"].add(el["kind"])
                    if el.get("visible"):
                        row["devices"].add(dname)
                        row["max_css_w"][dname] = max(row["max_css_w"].get(dname, 0), el["rw"])
                    if el.get("alt") is not None:
                        row["alt"] = el["alt"]
                print(f"{dname} {path}: {len(data['elements'])} elements")
            ctx.close()
        browser.close()

    # Natural size for backgrounds: read it from the downloaded file via a tiny decode in the browser is costly;
    # instead parse WxH from WordPress sub-size names when present.
    rows = []
    for r in merged.values():
        if not r["nw"]:
            m = re.search(r"-(\d+)x(\d+)\.\w+(\?|$)", r["url"])
            if m:
                r["nw"], r["nh"] = int(m.group(1)), int(m.group(2))
        r["pages"] = sorted(r["pages"])
        r["kinds"] = sorted(r["kinds"])
        r["devices"] = sorted(r["devices"])
        rows.append(r)
    rows.sort(key=lambda r: -r["bytes"])
    with open("image-audit.json", "w") as f:
        json.dump({"base": BASE, "pages": pages, "images": rows}, f, indent=1)
    print(f"{len(rows)} images written")


if __name__ == "__main__":
    main()
