#!/usr/bin/env python3
"""Screenshot the first element matching a CSS selector on two pages, for a side-by-side look.
usage: shot_element.py SELECTOR LIVE_URL COPY_URL  -> shot-el-live.png, shot-el-copy.png"""
import sys
from playwright.sync_api import sync_playwright

sel, pages = sys.argv[1], {"live": sys.argv[2], "copy": sys.argv[3]}
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, url in pages.items():
        for w, tag in ((1366, ""), (390, "-mobile")):
            pg = b.new_page(viewport={"width": w, "height": 900})
            pg.goto(url, wait_until="load", timeout=60000)
            # dismiss a blocking disclaimer popup if there is one
            for t in ("Accept", "I Agree", "I agree"):
                try:
                    pg.get_by_role("button", name=t).first.click(timeout=1500)
                    break
                except Exception:
                    pass
            el = pg.locator(f"{sel} >> visible=true").first
            el.wait_for(state="visible", timeout=15000)
            el.evaluate("e => e.scrollIntoView({block: 'center'})")
            pg.wait_for_timeout(1500)
            el.screenshot(path=f"shot-el-{name}{tag}.png")
            print(f"{name}{tag}: {el.bounding_box()}")
            pg.close()
    b.close()
