#!/usr/bin/env python3
"""
Preview: the menu arrows and read-more arrows drawn as inline SVG instead of the icon font.
Used by check.yml when icons_preview=yes. Read-only: nothing changes on the site.
Usage: python3 scripts/preview_icons.py https://site.example/path/
Loads the page as it is ("before") and with mirror.inline_font_icons applied to its HTML
("after"), records whether fa-solid-900.woff2 was downloaded, and takes screenshots:
shot-icons-{before,after}-{menu,readmore,mobile}.png
"""
import os
import sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mirror  # noqa: E402

url = sys.argv[1]
failures = []


def accept_popup(page):
    for _ in range(40):
        btn = page.locator("dialog[open]").get_by_text("Accept", exact=True)
        if btn.count() and btn.first.is_visible():
            btn.first.click()
            page.wait_for_timeout(300)
            return
        page.wait_for_timeout(250)


def run(browser, after, mobile):
    ctx = browser.new_context(**({"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2,
                                  "is_mobile": True, "has_touch": True} if mobile else
                                 {"viewport": {"width": 1366, "height": 900}}))
    page = ctx.new_page()
    fonts = []
    page.on("request", lambda r: fonts.append(r.url) if "fa-solid-900" in r.url or "fa-regular" in r.url else None)
    if after:
        def serve(route, _req=None):
            resp = route.fetch()
            body = mirror.inline_font_icons(resp.text())
            route.fulfill(response=resp, body=body)
        page.route(url, serve)
    page.goto(url, wait_until="load", timeout=60000)
    accept_popup(page)
    page.wait_for_timeout(1500)
    tag = ("after" if after else "before")
    svgs = page.locator(".pi-svg").count()
    if mobile:
        toggle = page.locator(".hfe-nav-menu__toggle:visible").first
        if toggle.count():
            toggle.click()
            page.wait_for_timeout(600)
            arrow = page.locator(".hfe-nav-menu .sub-arrow:visible").first
            if arrow.count():
                arrow.click()
                page.wait_for_timeout(600)
        page.screenshot(path=f"shot-icons-{tag}-mobile.png")
    else:
        item = page.locator(".hfe-nav-menu .menu-item-has-children:visible").first
        if item.count():
            item.hover()
            page.wait_for_timeout(700)
        page.screenshot(path=f"shot-icons-{tag}-menu.png", clip={"x": 500, "y": 0, "width": 866, "height": 420})
        media = page.locator(".eael-entry-media").first
        if media.count():
            media.scroll_into_view_if_needed()
            media.hover()
            page.wait_for_timeout(700)
            box = media.bounding_box()
            if box:
                page.screenshot(path=f"shot-icons-{tag}-readmore.png",
                                clip={"x": max(box["x"] - 20, 0), "y": max(box["y"] - 20, 0),
                                      "width": box["width"] + 40, "height": box["height"] + 40})
    print(f"{tag} {'mobile' if mobile else 'desktop'}: icon font downloads = {len(fonts)}, inline SVG icons = {svgs}")
    ctx.close()
    return fonts


with sync_playwright() as p:
    b = p.chromium.launch()
    for mobile in (False, True):
        run(b, False, mobile)
        if run(b, True, mobile):
            failures.append(f"icon font still downloads ({'mobile' if mobile else 'desktop'})")
    b.close()

if failures:
    print("FAIL " + "; ".join(failures))
    sys.exit(1)
print("Icons preview: the icon font is no longer downloaded")
