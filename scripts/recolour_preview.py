#!/usr/bin/env python3
"""Before/after screenshots of page sections with some colours swapped in the browser only.
usage: recolour_preview.py URL "#from1,#from2=#to" "sel1|sel2|..."  -> shot-rc-<n>-before.png / -after.png"""
import sys
from playwright.sync_api import sync_playwright

url, mapping, sels = sys.argv[1], sys.argv[2], sys.argv[3].split("|")
src, dst = mapping.split("=")
def rgb(h):
    h = h.strip().lstrip("#")
    return f"rgb({int(h[0:2],16)}, {int(h[2:4],16)}, {int(h[4:6],16)})"
froms = [rgb(h) for h in src.split(",")]
to = "#" + dst.strip().lstrip("#")
JS = """([froms, to]) => {
  let n = 0;
  for (const el of document.querySelectorAll('*')) {
    const cs = getComputedStyle(el);
    for (const [prop, css] of [['color','color'],['backgroundColor','background-color'],['borderTopColor','border-color'],['fill','fill'],['outlineColor','outline-color']]) {
      if (froms.includes(cs[prop])) { el.style.setProperty(css, to, 'important'); n++; }
    }
  }
  return n;
}"""
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, tag in ((1366, ""), (390, "-mobile")):
        pg = b.new_page(viewport={"width": w, "height": 900})
        pg.goto(url, wait_until="load", timeout=90000)
        for t in ("Accept", "ACCEPT"):
            try:
                pg.get_by_text(t, exact=True).first.click(timeout=3000)
                break
            except Exception:
                pass
        pg.wait_for_timeout(1500)
        # scroll through once so entrance animations run
        h = pg.evaluate("document.body.scrollHeight")
        for y in range(0, h, 600):
            pg.evaluate(f"window.scrollTo(0,{y})"); pg.wait_for_timeout(150)
        pg.wait_for_timeout(1500)
        for i, s in enumerate(sels):
            el = pg.locator(f"{s} >> visible=true").first
            try:
                el.wait_for(state="visible", timeout=5000)
            except Exception:
                print(f"{s}{tag}: not visible"); continue
            el.screenshot(path=f"shot-rc-{i}{tag}-before.png")
        n = pg.evaluate(JS, [froms, to])
        print(f"{tag or 'desktop'}: recoloured {n} properties")
        pg.wait_for_timeout(500)
        for i, s in enumerate(sels):
            el = pg.locator(f"{s} >> visible=true").first
            try:
                el.screenshot(path=f"shot-rc-{i}{tag}-after.png")
            except Exception:
                pass
        pg.close()
    b.close()
