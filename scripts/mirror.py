#!/usr/bin/env python3
"""
Static exporter for a WordPress site.

Crawls the site starting from the home page, robots.txt and the XML sitemaps,
downloads every same-site page and asset it can find (including srcset,
data-* attributes, CSS url() references and JSON-escaped URLs in scripts),
rewrites the source address to the target address, and writes a folder that
can be deployed to any static host (Cloudflare Pages, Netlify, ...).

Standard library only. Usage:

  python3 -I scripts/mirror.py --source https://example.com --target "" --out site

  --target ""                      -> links become root-relative (test deploys)
  --target https://example.com     -> links point at the final domain
"""

import argparse
import base64
import concurrent.futures
import hashlib
import json
import os
import shutil
import posixpath
import html
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# Some shared-host firewalls reject user agents that don't start with "Mozilla/5.0"
USER_AGENT = "Mozilla/5.0 (compatible; WP-Static-Export/1.1; owner-run site export)"
MAX_FILES = 18000          # Cloudflare Pages free plan allows 20,000
WORKERS = 8                # was 4; the crawl pauses 45 s if the host starts refusing requests
TIMEOUT = 20
RETRIES = 1
CHUNK = 100                # URLs per progress line / budget check
BLOCK_CODES = {403, 406, 429, 503, 508}

SKIP_PREFIXES = (
    "/wp-admin", "/wp-login.php", "/xmlrpc.php", "/wp-json",
    "/wp-cron.php", "/wp-comments-post.php", "/comments/feed",
    "/cdn-cgi/",
)
ASSET_EXT = {
    ".css", ".js", ".mjs", ".json", ".map", ".png", ".jpg", ".jpeg", ".gif",
    ".webp", ".avif", ".svg", ".ico", ".bmp", ".tif", ".tiff", ".woff",
    ".woff2", ".ttf", ".otf", ".eot", ".mp4", ".webm", ".ogg", ".mp3",
    ".wav", ".pdf", ".txt", ".xml", ".xsl", ".zip", ".csv", ".doc",
    ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
}
TEXT_EXT = {".css", ".js", ".mjs", ".json", ".xml", ".xsl", ".txt", ".svg", ".html", ".htm"}

ATTR_RE = re.compile(
    r"""\s(href|src|srcset|poster|action|content|data-[\w-]+)\s*=\s*(["'])(.*?)\2""",
    re.IGNORECASE | re.DOTALL,
)
# href/src/action/poster always hold an address. content= and data-* usually hold
# plain text (titles, IDs, sizes), so only accept values that clearly look like one.
URL_ATTRS = {"href", "src", "action", "poster"}
LOOKS_LIKE_URL = re.compile(r"^(?:https?:)?//|^/(?!/)|^\.\.?/")
CSS_URL_RE = re.compile(r"""url\(\s*(['"]?)([^'")]+?)\1\s*\)""", re.IGNORECASE)
CSS_IMPORT_RE = re.compile(r"""@import\s+(['"])([^'"]+)\1""", re.IGNORECASE)
LOC_RE = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.IGNORECASE)
XSL_RE = re.compile(r"""<\?xml-stylesheet[^>]*href=["']([^"']+)["']""", re.IGNORECASE)


def log(*a):
    print(*a, flush=True)



# ---------- Elementor markup fixes (PageSpeed / Lighthouse) ----------
# Accordion and Toggle titles wrap the text in <a tabindex="0"> with no href: a second tab stop
# inside the role="button" title, and an uncrawlable link to Lighthouse. A span keeps the class
# (and so Elementor's title styles) without either problem.
ACCORDION_LINK_RE = re.compile(
    r'<a\s+class="(elementor-(?:accordion|toggle)-title)"(?:\s+tabindex="0")?\s*>(.*?)</a>', re.S)
# Elementor's tabs script also sets aria-selected on those role="button" titles when one opens,
# which role="button" doesn't allow. This removes it whenever it is set.
ARIA_FIX_JS = (
    '<script id="static-export-aria-fix">(function(){'
    'var s=\'.elementor-accordion .elementor-tab-title[role="button"][aria-selected],'
    '.elementor-toggle .elementor-tab-title[role="button"][aria-selected]\';'
    'function f(){document.querySelectorAll(s).forEach(function(e){e.removeAttribute("aria-selected")})}'
    'f();new MutationObserver(f).observe(document.documentElement,'
    '{subtree:true,attributes:true,attributeFilter:["aria-selected"]})})();</script>')


# The title itself is a heading (h6 etc., the widget's "Title HTML Tag") with role="button",
# which a heading can't take. A div keeps the class, the role and the styles bound to the class.
TAB_TITLE_RE = re.compile(
    r'<(h[1-6]|p|span)(\s[^>]*class="elementor-tab-title[^"]*"[^>]*role="button"[^>]*)>(.*?)</\1>', re.S)


# Images marked fetchpriority="low" (Image Prioritizer: not in the first screen) but without
# loading="lazy" still download at once, even in sections hidden on this device. Lazy-load them.
IMG_TAG_RE = re.compile(r"<img\b[^>]*>", re.I)


def lazy_low_priority_images(html):
    def fix(m):
        tag = m.group(0)
        if 'fetchpriority="low"' in tag and "loading=" not in tag:
            return '<img loading="lazy"' + tag[4:]
        return tag
    return IMG_TAG_RE.sub(fix, html)


LINK_TAG_RE = re.compile(r"<link\b[^>]*>", re.I)


def drop_stale_od_preloads(html):
    """Optimization Detective adds image preloads from measurements of real visits. A static
    copy can't send it new measurements, so its preloads go stale when an image changes (e.g.
    a new phone background still preloads the old picture). Where the page also has a
    hand-written image preload (a WPCode snippet), that one wins: drop Optimization Detective's."""
    links = LINK_TAG_RE.findall(html)
    def is_img_preload(t):
        return re.search(r'rel=["\']?preload', t, re.I) and re.search(r'as=["\']?image', t, re.I)
    if not any(is_img_preload(t) and "data-od-added-tag" not in t for t in links):
        return html
    return LINK_TAG_RE.sub(lambda m: "" if "data-od-added-tag" in m.group(0) and is_img_preload(m.group(0))
                           else m.group(0), html)


# Font Awesome icons that plugins still print as <i> tags (Elementor's own widgets already use
# inline SVG). Drawing them as SVG means no page needs the 79 KB fa-solid-900.woff2 font.
FA5_PATHS = {
    "chevron-right": ("0 0 320 512", "M285.476 272.971L91.132 467.314c-9.373 9.373-24.569 9.373-33.941 0l-22.667-22.667c-9.357-9.357-9.375-24.522-.04-33.901L188.505 256 34.484 101.255c-9.335-9.379-9.317-24.544.04-33.901l22.667-22.667c9.373-9.373 24.569-9.373 33.941 0L285.475 239.03c9.373 9.372 9.373 24.568.001 33.941z"),
    "angle-down": ("0 0 320 512", "M143 352.3L7 216.3c-9.4-9.4-9.4-24.6 0-33.9l22.6-22.6c9.4-9.4 24.6-9.4 33.9 0l96.4 96.4 96.4-96.4c9.4-9.4 24.6-9.4 33.9 0l22.6 22.6c9.4 9.4 9.4 24.6 0 33.9l-136 136c-9.2 9.4-24.4 9.4-33.8 0z"),
}
FA_I_RE = re.compile(r'<i class="fas fa-(chevron-right)" aria-hidden="true"></i>')
HFE_ARROW = "<span class='hfe-menu-toggle sub-arrow hfe-menu-child-0'><i class='fa'></i></span>"
ICON_CSS = ('<style id="pi-inline-icons">.pi-svg{display:inline-block;width:.625em;height:1em;'
            'fill:currentColor;vertical-align:-.125em}i.pi-fa{font-style:normal}'
            '.sub-arrow i.pi-arr{font-style:normal}.sub-arrow i.pi-arr:before{content:none!important}'
            '.sub-arrow i.pi-arr .pi-svg{transition:transform .2s}'
            '.sub-menu-active .sub-arrow i.pi-arr .pi-svg,.menu-active .sub-arrow i.pi-arr .pi-svg{transform:rotate(180deg)}'
            '.hfe-nav-menu__layout-horizontal .menu-item-has-children ul a .sub-arrow i.pi-arr .pi-svg{transform:rotate(-90deg)}'
            '</style>')


def fa_svg(name):
    box, d = FA5_PATHS[name]
    return f'<svg class="pi-svg" aria-hidden="true" viewBox="{box}" xmlns="http://www.w3.org/2000/svg"><path d="{d}"/></svg>'


def inline_font_icons(html):
    """Swap the Font Awesome font icons left on the site (Essential Addons' post-grid read-more
    chevron, the Header Footer Elementor menu's dropdown arrows) for inline SVG, so browsers
    never download the icon font."""
    n = 0
    # Keep the <i> (without Font Awesome's classes): the plugins style it (colour, size, hover motion)
    html, k = FA_I_RE.subn(lambda m: '<i class="pi-fa" aria-hidden="true">' + fa_svg(m.group(1)) + '</i>', html); n += k
    if HFE_ARROW in html and "hfe-submenu-icon-arrow" in html:
        k = html.count(HFE_ARROW); n += k
        html = html.replace(HFE_ARROW, HFE_ARROW.replace("<i class='fa'></i>", "<i class='pi-arr'>" + fa_svg("angle-down") + "</i>"))
    if n and "pi-inline-icons" not in html:
        html = re.sub(r"(</head>)", ICON_CSS.replace("\\", "\\\\") + r"\1", html, count=1, flags=re.I)
    return html


def fix_elementor_markup(html):
    html = lazy_low_priority_images(html)
    html = drop_stale_od_preloads(html)
    html = inline_font_icons(html)
    html = ACCORDION_LINK_RE.sub(r'<span class="\1">\2</span>', html)
    html = TAB_TITLE_RE.sub(r'<div\2>\3</div>', html)
    if ("elementor-accordion" in html or "elementor-toggle" in html) and "static-export-aria-fix" not in html:
        html = re.sub(r"(</body>)", ARIA_FIX_JS.replace("\\", "\\\\") + r"\1", html, count=1, flags=re.I)
    return html

SCRIPT_BLOCK_RE = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.I | re.S)
EMOJI_STYLE_RE = re.compile(r"<style\b[^>]*\bid=[\"']wp-emoji-styles-inline-css[\"'][^>]*>.*?</style>\s*", re.I | re.S)


def drop_emoji_scripts(html):
    """WordPress's emoji fallback for old browsers (what the caching plugins' "remove emoji" did)."""
    html = EMOJI_STYLE_RE.sub("", html)
    return SCRIPT_BLOCK_RE.sub(
        lambda m: "" if re.search(r"wpemojiSettings|wp-emoji-settings|wp-emoji-loader", m.group(0)) else m.group(0), html)


def defer_script_tags(html, mode):
    """Let the page draw before its scripts run, keeping the order they run in.
    mode "external": add defer to script files (as WP-Optimize did on dictummedia).
    mode "all": also turn inline scripts into deferred data: addresses (as LiteSpeed Cache did on
    prenupindia), so an inline script that needs jQuery still runs after it.
    The settings WordPress prints for a script that is already async (id "X-js-extra" or "X-js-before"
    for "X-js", e.g. Kadence's menu) stay inline: that script may run before anything deferred.
    Left alone: modules, JSON and other data blocks, scripts already async or deferred, and any
    script marked data-no-defer, data-no-optimize or data-cfasync="false"."""
    async_ids = {i for tag in re.findall(r"<script\b[^>]*>", html, re.I)
                 if re.search(r"""\sasync(?=[\s=>/])""", re.sub(r"""=\s*("[^"]*"|'[^']*')""", "= ", tag), re.I)
                 for i in re.findall(r"""\bid=["']([^"']+)["']""", tag)}

    def fix(m):
        if m.group(1) is None:             # a comment: leave it, scripts inside it included
            return m.group(0)
        attrs, body = m.group(1), m.group(2)
        names = re.sub(r"""=\s*("[^"]*"|'[^']*'|[^\s"']+)""", " ", attrs).lower().split()
        if (set(names) & {"async", "defer", "nomodule", "data-no-defer", "data-no-optimize"}
                or re.search(r"""\bdata-cfasync=["']?false""", attrs, re.I)):
            return m.group(0)
        t = re.search(r"""\btype=["']?([^"'\s>]*)""", attrs, re.I)
        if t and t.group(1).lower() not in ("", "text/javascript", "application/javascript"):
            return m.group(0)
        if re.search(r"\bsrc\s*=", attrs, re.I):
            return f"<script{attrs} defer>{body}</script>"
        if mode != "all" or not body.strip() or "document.write" in body or "document.currentScript" in body:
            return m.group(0)
        own = re.search(r"""\bid=["']([^"']+)-(?:extra|before|translations)["']""", attrs, re.I)
        if own and own.group(1) in async_ids:
            return m.group(0)
        data = base64.b64encode(body.encode("utf-8")).decode("ascii")
        return f'<script{attrs} src="data:text/javascript;base64,{data}" defer></script>'
    return re.sub(r"<!--.*?-->|" + SCRIPT_BLOCK_RE.pattern, fix, html, flags=re.I | re.S)


# Feeds --strict leaves out: one article's (comments) feed, and tag feeds. Site, section and writer feeds stay.
SKIP_FEEDS_RE = re.compile(r"^/(?:\d{4}/\d{2}/\d{2}/[^/]+|tag/.+)/feed/(?:atom/)?$")
FEED_LINK_RE = re.compile(r"""<link\b[^>]*type=["']application/(?:rss|atom)\+xml["'][^>]*>\s*""", re.I)
FIREWALL_RE = re.compile(rb"<title>\s*One moment, please", re.I)
PICTURE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif"}
STATS_FILE = "build-stats.json"

# --reuse-dir: pages kept between builds, so a publish fetches only what it changed
ARCHIVE_RE = re.compile(r"^/(?:category|tag|author)/(?:(?!page/|feed/)[^/]+/)+")
MAIN_RE = re.compile(r"<main\b.*?</main>", re.I | re.S)
HREF_RE = re.compile(r"""\shref=["']([^"'#?]+)""", re.I)
FULL_EVERY_DAYS = 7

_TM_SESSIONS = {}  # origin -> opener holding the tracker post-password cookie


class Exporter:
    def __init__(self, source, target, out, noindex, extra_urls, max_minutes=25,
                 plugin_zip_base="https://downloads.wordpress.org/plugin/", site_dir=None, replaces=(), min_files=100, merge_css=False, early_hints=False,
                 merge_inline_css=False, defer_js="", drop_emoji=False, page_query="",
                 strict=False, workers=WORKERS, cache_dir="", stats_url="", page_drop=1.0,
                 reuse_dir="", full=False):
        # For large sites (--strict): publish a complete export or nothing
        self.strict = strict
        self.workers = workers
        self.cache_dir = os.path.abspath(cache_dir) if cache_dir else ""
        self.stats_url = stats_url
        self.page_drop = page_drop
        self.cap_hit = False
        self.pages = 0
        self.cached = 0
        self.reuse_dir = os.path.abspath(reuse_dir) if reuse_dir and strict else ""
        self.full = full
        self.old_pages = {}        # url -> file name of the body kept from the last build
        self.new_pages = {}        # the same, for the next build
        self.articles = {}         # url -> lastmod, from the article sitemaps
        self.stale = set()         # articles changed or gone since the last build
        self.dirty = set()         # archives (category, tag, author) that must be read again
        self.fresh = {}            # url -> answer already fetched while planning
        self.full_at = time.time()
        self.look = ""
        self.reused = 0
        self.merge_css = merge_css
        self.merge_inline_css = merge_inline_css
        self.defer_js = defer_js           # "", "external" or "all" (see defer_scripts)
        self.drop_emoji = drop_emoji
        # QUERY@MARK: used only while the home page's HTML contains MARK (see run)
        self.page_query, _, self.page_query_mark = page_query.lstrip("?&").partition("@")
        self.early_hints = early_hints
        src = source.rstrip("/")
        p = urllib.parse.urlsplit(src)
        if p.scheme not in ("http", "https") or not p.netloc:
            sys.exit(f"--source must be a full URL, got {source!r}")
        self.source = src
        self.host = p.netloc.lower()
        self.bare_host = self.host[4:] if self.host.startswith("www.") else self.host
        self.hosts = {self.bare_host, "www." + self.bare_host}
        self.target = target.rstrip("/")
        # Links that already point at the published address (e.g. ankurborwankar.com while the
        # WordPress lives at wp.ankurborwankar.com) are fetched from the WordPress host instead.
        self.alias_hosts = set()
        if self.target:
            th = urllib.parse.urlsplit(self.target).netloc.lower()
            tb = th[4:] if th.startswith("www.") else th
            if tb and tb != self.bare_host:
                self.alias_hosts = {tb, "www." + tb}
        self.source_scheme = p.scheme
        self.out = os.path.abspath(out)
        self.noindex = noindex
        self.extra_urls = extra_urls

        self.seen = set()          # normalised URLs already queued
        self.saved = {}            # local path -> source URL
        self.failed = []           # (url, reason)
        self.redirects = {}        # path -> path (pages only)
        self.home_ok = False
        self.deadline = time.time() + max_minutes * 60
        self.out_of_time = False
        self.reason_examples = {}  # reason -> first few URLs
        self.plugin_versions = {}  # plugin slug -> {versions seen in ?ver=}
        self.plugin_zip_base = plugin_zip_base.rstrip("/") + "/"
        # Folder holding this site's redirects.txt and robots.txt (default: scripts/)
        self.site_dir = site_dir or os.path.dirname(os.path.abspath(__file__))
        self.min_files = min_files
        # OLD=NEW text fixes applied to every text file before links are read
        # (e.g. an old temporary host left behind in the content). Also JSON-escaped.
        self.replaces = []
        for old, new in replaces:
            self.replaces.append((old, new))
            if "/" in old:
                self.replaces.append((old.replace("/", "\\/"), new.replace("/", "\\/")))

    # ---------- URL helpers ----------

    def normalise(self, raw, base):
        """Return an absolute same-site URL (no fragment), or None."""
        if not raw:
            return None
        raw = raw.strip().replace("\\/", "/").replace("&amp;", "&")
        if raw.startswith(("data:", "mailto:", "tel:", "javascript:", "#", "about:", "blob:")):
            return None
        if "{{" in raw or "${" in raw or "<" in raw or re.search(r"\s", raw):
            return None
        try:
            url = urllib.parse.urljoin(base, raw)
            p = urllib.parse.urlsplit(url)
        except ValueError:
            return None
        if p.scheme not in ("http", "https"):
            return None
        if p.netloc.lower() in self.alias_hosts:
            p = p._replace(scheme=self.source_scheme, netloc=self.host)
        elif p.netloc.lower() not in self.hosts:
            return None
        path = p.path or "/"
        if any(path.startswith(s) for s in SKIP_PREFIXES):
            return None
        if self.strict and SKIP_FEEDS_RE.match(path):
            return None
        ext = posixpath.splitext(path)[1].lower()
        # Folder addresses inside wp-content / wp-includes are not files or pages
        if path.startswith(("/wp-content/", "/wp-includes/")) and not ext:
            return None
        query = p.query
        if ext in ASSET_EXT:
            m = re.match(r"/wp-content/plugins/([\w.-]+)/", path)
            if m and query:
                ver = urllib.parse.parse_qs(query).get("ver", [""])[0]
                if re.fullmatch(r"[\w.+-]{1,40}", ver or ""):
                    self.plugin_versions.setdefault(m.group(1), set()).add(ver)
            query = ""                       # ?ver=1.2 -> same file
        elif query:
            return None                      # ?s=, ?p=, ?replytocom= ... skip
        return urllib.parse.urlunsplit((p.scheme, p.netloc.lower(), path, query, ""))

    def local_path(self, url, is_page):
        p = urllib.parse.urlsplit(url)
        path = urllib.parse.unquote(p.path or "/")
        if path.endswith("/"):
            path += "index.html"
        elif is_page and not posixpath.splitext(path)[1]:
            path += "/index.html"
        path = posixpath.normpath("/" + path.lstrip("/"))
        full = os.path.abspath(os.path.join(self.out, path.lstrip("/")))
        if not full.startswith(self.out + os.sep):
            return None
        return full

    # ---------- fetching ----------

    def tm_opener(self, url):
        """For the gated tracker page only: an opener that has the WordPress post-password cookie.
        The password comes from the TM_PAGE_PASSWORD environment variable (a GitHub secret)."""
        sp = urllib.parse.urlsplit(url)
        origin = f"{sp.scheme}://{sp.netloc}"
        if origin not in _TM_SESSIONS:
            import http.cookiejar
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            pw = os.environ.get("TM_PAGE_PASSWORD", "")
            if pw:
                body = urllib.parse.urlencode({"post_password": pw}).encode()
                try:
                    opener.open(urllib.request.Request(origin + "/wp-login.php?action=postpass", data=body,
                                                       headers={"User-Agent": USER_AGENT}), timeout=TIMEOUT)
                except Exception as e:  # a failed unlock shows up as a password form below
                    print(f"warning: tracker password request failed: {e}", file=sys.stderr)
            _TM_SESSIONS[origin] = opener
        return _TM_SESSIONS[origin]

    def fetch(self, url, timeout=TIMEOUT, retries=RETRIES):
        last = None
        headers = {"User-Agent": USER_AGENT}
        opener = None
        if urllib.parse.urlsplit(url).path.startswith("/tm-tracker-38a0b29"):
            # Cloudflare Access service token, sent only for the gated tracker path on the WordPress host
            cid, csecret = os.environ.get("CF_ACCESS_CLIENT_ID", ""), os.environ.get("CF_ACCESS_CLIENT_SECRET", "")
            if cid and csecret:
                headers["CF-Access-Client-Id"] = cid
                headers["CF-Access-Client-Secret"] = csecret
            opener = self.tm_opener(url)
        for attempt in range(retries + 1):
            # Non-ASCII characters (e.g. an en dash in an upload's file name) must be percent-encoded
            req = urllib.request.Request(urllib.parse.quote(url, safe=":/?&=%#@+,;~!$'()*[]"),
                                         headers=headers)
            try:
                with (opener.open(req, timeout=timeout) if opener else urllib.request.urlopen(req, timeout=timeout)) as r:
                    return r.status, r.headers.get("Content-Type", ""), r.read(), r.geturl()
            except urllib.error.HTTPError as e:
                body = e.read() if e.code == 404 else b""
                return e.code, e.headers.get("Content-Type", "") if e.headers else "", body, url
            except Exception as e:  # network hiccup: retry
                last = e
                time.sleep(1.5 * (attempt + 1))
        return 0, "", b"", f"{url} ({last})"

    def fetch_page(self, url):
        """fetch(), adding --page-query to page addresses (never to files). The query is taken
        back off the final address, so redirects are recorded as if it had not been there."""
        if not self.page_query or posixpath.splitext(urllib.parse.urlsplit(url).path)[1].lower() in ASSET_EXT:
            return self.fetch(url)
        status, ctype, body, final = self.fetch(url + ("&" if "?" in url else "?") + self.page_query)
        return status, ctype, body, self.strip_page_query(final)

    def strip_page_query(self, text):
        """Remove --page-query from addresses WordPress printed back into the page."""
        if not self.page_query or self.page_query not in text:
            return text
        q = re.escape(self.page_query)
        text = re.sub(r"\?" + q + r"&(?:amp;|#0?38;)?", "?", text)
        return re.sub(r"(?:\?|&(?:amp;|#0?38;)?)" + q, "", text)

    # ---------- link extraction ----------

    def extract(self, text, base, kind):
        found = set()

        def add(raw):
            u = self.normalise(raw, base)
            if u:
                found.add(u)

        if kind in ("html", "svg"):
            for name, _, val in ATTR_RE.findall(text):
                name = name.lower()
                val = val.strip()
                if not val or name.startswith("data-od-") or val.startswith("/HTML/"):
                    continue                                      # Performance Lab page-structure labels
                if name.endswith("srcset"):                       # srcset, data-srcset
                    for part in val.split(","):
                        bits = part.strip().split()
                        if bits:
                            add(bits[0])
                elif name in URL_ATTRS:
                    add(val)
                elif LOOKS_LIKE_URL.search(val) and not re.search(r"\s", val):
                    add(val)                                      # content=, data-* that are addresses
        if kind in ("html", "css", "svg"):
            for _, val in CSS_URL_RE.findall(text):
                add(val)
            for _, val in CSS_IMPORT_RE.findall(text):
                add(val)
        if kind == "xml":
            for val in LOC_RE.findall(text):
                add(val)
            for val in XSL_RE.findall(text):
                add(val)
        # Absolute and JSON-escaped references anywhere (inline JSON, JS config)
        for h in self.hosts:
            for m in re.finditer(r"(https?):(?:\\?/){2}" + re.escape(h) + r"((?:\\?/)[^\s\"'<>()\\]*(?:\\/[^\s\"'<>()\\]*)*)", text):
                add(m.group(1) + "://" + h + m.group(2).replace("\\/", "/"))
        return found

    # ---------- rewriting ----------

    def rewrite(self, text):
        tgt = self.target
        for h in sorted(self.hosts, key=len, reverse=True):
            for scheme in ("https:", "http:"):
                # plain
                text = text.replace(f"{scheme}//{h}/", f"{tgt}/")
                text = re.sub(re.escape(f"{scheme}//{h}") + r"(?![\w.-])", (tgt or "/").replace("\\", "\\\\"), text)
                # JSON-escaped
                esc_t = tgt.replace("/", "\\/")
                text = text.replace(f"{scheme}\\/\\/{h}\\/", f"{esc_t}\\/")
                text = re.sub(re.escape(f"{scheme}\\/\\/{h}") + r"(?![\w.-])", (esc_t or "\\/").replace("\\", "\\\\"), text)
            # protocol-relative //host/...
            text = re.sub(r"(?<![:\w\\])//" + re.escape(h) + r"/", (tgt + "/").replace("\\", "\\\\"), text)
        return text

    DATA_JS_RE = re.compile(r"data:(text/javascript|application/javascript);base64,([A-Za-z0-9+/]+={0,2})")

    def rewrite_data_scripts(self, text, base):
        """Decode base64 inline scripts (data:text/javascript;base64,...), apply the same
        replaces and host rewrite as the page, collect their links, and encode them again."""
        links = set()

        def fix(m):
            try:
                js = base64.b64decode(m.group(2), validate=True).decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                return m.group(0)
            for old, new in self.replaces:
                js = js.replace(old, new)
            links.update(self.extract(js, base, "text"))
            js = self.rewrite(js)
            return f"data:{m.group(1)};base64," + base64.b64encode(js.encode("utf-8")).decode("ascii")

        return self.DATA_JS_RE.sub(fix, text), sorted(links)

    # ---------- only what changed (--reuse-dir) ----------

    def archive_of(self, url):
        m = ARCHIVE_RE.match(urllib.parse.urlsplit(url).path)
        return m.group(0) if m else ""

    def main_articles(self, body, known):
        """The articles listed in a page's <main>, in order."""
        text = body.decode("utf-8", errors="replace")
        m = MAIN_RE.search(text)
        return [h for h in HREF_RE.findall(m.group(0) if m else text) if h in known]

    def links_to(self, body, urls):
        return any(h in urls for h in HREF_RE.findall(body.decode("utf-8", errors="replace")))

    def kept_body(self, name):
        try:
            with open(os.path.join(self.reuse_dir, os.path.basename(name)), "rb") as f:
                return f.read()
        except OSError:
            return None

    def read_sitemaps(self):
        """{article: lastmod} from the post sitemaps, or None if any of them can't be read."""
        status, _, body, _ = self.fetch(self.source + "/sitemap_index.xml")
        if status != 200:
            return None
        found = {}
        for child in LOC_RE.findall(body.decode("utf-8", errors="replace")):
            if not re.search(r"/post-sitemap\d*\.xml$", child):
                continue
            status, _, body, _ = self.fetch(child)
            if status != 200:
                return None
            for block in re.findall(r"<url>(.*?)</url>", body.decode("utf-8", errors="replace"), re.S):
                loc = LOC_RE.search(block)
                mod = re.search(r"<lastmod>([^<]*)</lastmod>", block)
                u = loc and self.normalise(loc.group(1), self.source + "/")
                if u and urllib.parse.urlsplit(u).path != "/":
                    found[u] = mod.group(1).strip() if mod else ""
        return found or None

    def look_of_site(self):
        """A mark of what every page shares (head, header, footer, menus, snippets), taken from
        the theme's "not found" page without its <main>. It changes when the design does."""
        status, _, body, _ = self.fetch_page(self.source + "/__static-export-404-check__/")
        if status != 404 or not body:
            return ""
        text = MAIN_RE.sub("", body.decode("utf-8", errors="replace"))
        text = re.sub(r"""(nonce["']?\s*[:=]\s*["'])[0-9a-f]{8,}""", r"\1", text)
        with open(__file__, "rb") as f:          # a changed builder also means a full build
            code = f.read()
        return hashlib.sha1(code + text.encode("utf-8")).hexdigest()

    def plan_reuse(self):
        """Decide which pages of the last build can be used again. Anything in doubt is fetched."""
        os.makedirs(self.reuse_dir, exist_ok=True)
        try:
            with open(os.path.join(self.reuse_dir, "state.json"), encoding="utf-8") as f:
                state = json.load(f)
        except (OSError, ValueError):
            state = {}
        articles = self.read_sitemaps()
        self.look = self.look_of_site()
        self.articles = articles or {}
        why = ("asked for" if self.full else
               "no earlier build kept" if not state.get("pages") else
               "the article sitemaps could not be read" if articles is None else
               "the design, menus or builder changed" if not self.look or self.look != state.get("look") else
               f"the last one is over {FULL_EVERY_DAYS} days old"
               if time.time() - state.get("full_at", 0) > FULL_EVERY_DAYS * 86400 else "")
        if why:
            log(f"Full build: {why}")
            return
        self.full_at = state["full_at"]
        self.old_pages = state["pages"]
        old = state.get("articles", {})
        self.stale = {u for u, mod in old.items() if not mod or articles.get(u) != mod}
        known = set(old) | set(articles)

        # A new or edited article says itself which archives list it now (it may sit deep in one)
        changed = [u for u, mod in articles.items() if u in self.stale or u not in old]
        if len(changed) > 200:
            log(f"Full build: {len(changed)} articles changed")
            self.old_pages, self.stale, self.full_at = {}, set(), time.time()
            return
        listed = set()
        for url in changed:
            answer = self.fetch_page(url)
            self.fresh[url] = answer
            text = answer[2].decode("utf-8", errors="replace")
            main = MAIN_RE.search(text)
            for href in HREF_RE.findall(main.group(0) if main else text):
                u = self.normalise(href, url)
                fam = u and self.archive_of(u)
                while fam and fam.count("/") > 2:      # and the parent categories
                    listed.add(fam)
                    fam = fam.rsplit("/", 2)[0] + "/"

        families = {}
        for url, name in self.old_pages.items():
            fam = self.archive_of(url)
            if fam:
                families.setdefault(fam, []).append((url, name))
        for fam, pages in families.items():
            # Tags are many and short, and an article's page lists its tags: no need to look at one
            # unless a changed article names it or it shows an article that was edited or removed
            if fam.startswith("/tag/"):
                if fam in listed or any(self.links_to(self.kept_body(n) or b"", self.stale) for _, n in pages):
                    self.dirty.add(fam)
                continue
            first = next((n for u, n in pages if urllib.parse.urlsplit(u).path == fam), None)
            url = self.source + fam
            answer = self.fetch_page(url)
            self.fresh[url] = answer
            before = self.kept_body(first) if first else None
            if (fam in listed or before is None or answer[0] != 200
                    or self.main_articles(before, known) != self.main_articles(answer[2], known)
                    or any(self.links_to(self.kept_body(n) or b"", self.stale) for _, n in pages)):
                self.dirty.add(fam)
        new = sum(1 for u in articles if u not in old)
        log(f"Only what changed: {new} new articles, {len(self.stale)} edited or removed, "
            f"{len(self.dirty)} of {len(families)} archives to read again")

    def reusable(self, url):
        """The kept body of this page if it is still right, else None. Only articles and the later
        pages of unchanged archives qualify; home, other pages, feeds and sitemaps are always read."""
        name = self.old_pages.get(url)
        if not name:
            return None
        fam = self.archive_of(url)
        if fam:
            first = urllib.parse.urlsplit(url).path == fam
            if fam in self.dirty or (first and not fam.startswith("/tag/")):
                return None
        elif url not in self.articles or url in self.stale:
            return None
        body = self.kept_body(name)
        if body is None or (not fam and self.links_to(body, self.stale)):
            return None
        return body

    def keep_page(self, url, body):
        name = hashlib.sha1(url.encode("utf-8")).hexdigest() + ".html"
        with open(os.path.join(self.reuse_dir, name), "wb") as f:
            f.write(body)
        self.new_pages[url] = name

    def save_reuse_state(self):
        keep = set(self.new_pages.values())
        for name in os.listdir(self.reuse_dir):
            if name.endswith(".html") and name not in keep:
                os.remove(os.path.join(self.reuse_dir, name))
        with open(os.path.join(self.reuse_dir, "state.json"), "w", encoding="utf-8") as f:
            json.dump({"full_at": self.full_at, "look": self.look, "articles": self.articles,
                       "pages": self.new_pages}, f)
        log(f"Pages taken from the last build: {self.reused}; kept for the next: {len(keep)}")

    # ---------- processing one URL ----------

    def cache_path(self, url):
        """Where an uploaded picture is kept between builds (--cache-dir), else None."""
        path = urllib.parse.unquote(urllib.parse.urlsplit(url).path)
        if not (self.cache_dir and path.startswith("/wp-content/uploads/")
                and posixpath.splitext(path)[1].lower() in PICTURE_EXT):
            return None
        full = os.path.abspath(os.path.join(self.cache_dir, posixpath.normpath(path).lstrip("/")))
        return full if full.startswith(self.cache_dir + os.sep) else None

    def process(self, url):
        kept = self.cache_path(url)
        if kept and os.path.isfile(kept):
            dest = self.local_path(url, False)
            if dest:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copyfile(kept, dest)
                self.saved[dest] = url
                self.cached += 1
                return url, [], None
        old = self.reusable(url) if self.reuse_dir else None
        if old is not None:
            status, ctype, body, final = 200, "text/html", old, url
            self.reused += 1
        else:
            answer = self.fresh.pop(url, None)
            status, ctype, body, final = answer if answer and answer[0] == 200 else self.fetch_page(url)
        if self.strict and status == 200 and FIREWALL_RE.search(body[:2000]):
            return url, [], "firewall page"
        if status == 0:
            return url, [], f"network error: {final}"
        if status >= 400:
            return url, [], f"HTTP {status}"

        ctype = ctype.split(";")[0].strip().lower()
        path_ext = posixpath.splitext(urllib.parse.urlsplit(url).path)[1].lower()
        is_page = ctype == "text/html" or (not path_ext and "html" in ctype)

        # Redirect to another site (e.g. /disclaimer-decline -> google.com): never save that
        # site's page as ours; the redirect itself belongs in the site's redirects.txt.
        if final != url and self.normalise(final, url) is None:
            return url, [], f"redirects off-site to {final[:80]} (not saved; add it to redirects.txt)"

        # Same-site redirect (e.g. /about -> /about/): record and save under the final URL
        fu = self.normalise(final, url) if final != url else None
        if fu and fu != url and is_page:
            a = urllib.parse.urlsplit(url).path or "/"
            b = urllib.parse.urlsplit(fu).path or "/"
            if a != b:
                self.redirects[a] = b
            url = fu

        dest = self.local_path(url, is_page)
        if not dest:
            return url, [], "unsafe path"

        if kept and status == 200 and ctype.startswith("image/"):
            os.makedirs(os.path.dirname(kept), exist_ok=True)
            with open(kept, "wb") as f:
                f.write(body)

        if is_page:
            kind = "html"
        elif ctype == "text/css" or path_ext == ".css":
            kind = "css"
        elif "xml" in ctype or path_ext in (".xml", ".xsl"):
            kind = "xml"
        elif path_ext == ".svg":
            kind = "svg"
        elif path_ext in TEXT_EXT or ctype.startswith("text/") or "javascript" in ctype or "json" in ctype:
            kind = "text"
        else:
            kind = "binary"

        if self.reuse_dir and kind == "html" and status == 200 and final == url:
            self.keep_page(url, body)

        links = []
        if kind != "binary":
            text = body.decode("utf-8", errors="replace")
            if kind == "html":
                text = self.strip_page_query(text)
                if self.drop_emoji:
                    text = drop_emoji_scripts(text)
                if self.strict:   # no links to the feeds that are left out
                    text = FEED_LINK_RE.sub(lambda m: "" if re.search(
                        r"/(?:\d{4}/\d{2}/\d{2}/[^/\"']+|tag/[^\"']+|comments)/feed/", m.group(0)) else m.group(0), text)
            for old, new in self.replaces:
                text = text.replace(old, new)
            links = self.extract(text, url, kind)
            keep_absolute = kind == "xml" or url.endswith("/robots.txt")
            if not (keep_absolute and self.target == ""):
                text = self.rewrite(text)
            if kind == "html":
                # LiteSpeed's deferred inline scripts are base64 data URIs; their URLs need the same treatment
                text, more = self.rewrite_data_scripts(text, url)
                links = list(links) + more
            if kind == "html":
                text = fix_elementor_markup(text)
            if kind == "html":
                # Lets scripts tell the static copy from WordPress (e.g. the form handler)
                text = re.sub(r"(<head(?:\s[^>]*)?>)", r'\1<meta name="static-export" content="1">', text, count=1, flags=re.I)
            body = text.encode("utf-8")

        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(body)
        self.saved[dest] = url
        if url.rstrip("/") == self.source or urllib.parse.urlsplit(url).path in ("", "/"):
            self.home_ok = True
            if kind == "html":
                t = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
                log(f"Home page: {len(body)} bytes, {len(links)} links, title {t.group(1).strip()[:80] if t else '-'!r}")
        return url, links, None

    # ---------- main loop ----------

    def run(self):
        os.makedirs(self.out, exist_ok=True)
        if self.page_query and self.page_query_mark:
            # Ask for plain pages only while the plugin is there: with a query in the address WordPress
            # no longer marks a custom menu link to the page being viewed as the current one.
            _, _, body, _ = self.fetch(self.source + "/")
            if self.page_query_mark.encode().lower() in body.lower():
                log(f"'{self.page_query_mark}' found on the home page: fetching pages with ?{self.page_query}")
            else:
                self.page_query = ""
        seeds = ["/", "/robots.txt", "/sitemap_index.xml", "/sitemap.xml", "/favicon.ico"] + self.extra_urls
        frontier = []
        for s in seeds:
            u = self.normalise(s, self.source + "/")
            if u and u not in self.seen:
                self.seen.add(u)
                frontier.append(u)

        if self.reuse_dir:
            self.plan_reuse()
        round_no = 0
        failures_path = os.path.join(self.out, ".export-failures.txt")
        open(failures_path, "w").close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.workers) as pool:
            while frontier and not self.out_of_time:
                round_no += 1
                # Pages first: they reveal the most new links
                frontier.sort(key=lambda u: 0 if not posixpath.splitext(urllib.parse.urlsplit(u).path)[1] else 1)
                log(f"Round {round_no}: {len(frontier)} URLs to fetch ({len(self.saved)} saved so far)")
                nxt = []
                for start in range(0, len(frontier), CHUNK):
                    if time.time() > self.deadline:
                        self.out_of_time = True
                        log("Time budget reached: stopping the crawl and deploying what was exported.")
                        break
                    chunk = frontier[start:start + CHUNK]
                    t0 = time.time()
                    ok, reasons = 0, {}
                    for url, links, err in pool.map(self.process, chunk):
                        if err:
                            self.failed.append((url, err))
                            reasons[err] = reasons.get(err, 0) + 1
                            ex = self.reason_examples.setdefault(err, [])
                            if len(ex) < 3:
                                ex.append(url)
                            with open(failures_path, "a", encoding="utf-8") as f:
                                f.write(f"{err}\t{url}\n")
                            continue
                        ok += 1
                        for l in links:
                            if l not in self.seen:
                                self.seen.add(l)
                                nxt.append(l)
                    summary = ", ".join(f"{k}: {v}" for k, v in sorted(reasons.items(), key=lambda kv: -kv[1])[:4])
                    log(f"  {start + len(chunk)}/{len(frontier)}  ok {ok}, failed {len(chunk) - ok}"
                        f"{' (' + summary + ')' if summary else ''}  [{time.time() - t0:.0f}s]")
                    blocked = sum(v for k, v in reasons.items() if k.startswith("HTTP ") and int(k[5:]) in BLOCK_CODES)
                    if blocked > len(chunk) / 3:
                        log("  The server seems to be refusing requests; pausing 45s before continuing.")
                        time.sleep(45)
                if len(self.saved) + len(nxt) > MAX_FILES:
                    self.cap_hit = True
                    log(f"WARNING: file cap {MAX_FILES} reached; stopping crawl")
                    nxt = nxt[: max(0, MAX_FILES - len(self.saved))]
                frontier = nxt

        if self.strict:
            self.retry_failed()
        self.add_plugin_chunks()
        self.prune_broken_srcset()
        self.shrink_images()
        self.freeze_ninja_forms()
        if self.merge_css:
            self.merge_blocking_css()
        self.write_404()
        if self.defer_js:
            self.defer_scripts()
        self.write_extras()
        self.report()
        if self.strict:
            self.require_complete()
        if self.reuse_dir:
            self.save_reuse_state()

    def retry_failed(self):
        """One more, slow try for what failed for any reason but "not there"."""
        def passing(e):
            return e != "HTTP 404" and not e.startswith(("redirects off-site", "unsafe"))
        todo = [(u, e) for u, e in self.failed if passing(e)]
        if not todo or self.out_of_time or len(todo) > 200:
            return
        log(f"Trying {len(todo)} failed URLs again, one at a time, after 60 s")
        time.sleep(60)
        self.failed = [(u, e) for u, e in self.failed if not passing(e)]
        queue = [u for u, _ in todo]
        while queue:
            if time.time() > self.deadline:
                self.out_of_time = True
                self.failed += [(u, "not tried: out of time") for u in queue]
                return
            url = queue.pop(0)
            _, links, err = self.process(url)
            if err:
                self.failed.append((url, err))
            for l in links:
                if l not in self.seen:
                    self.seen.add(l)
                    queue.append(l)
            time.sleep(1)

    def require_complete(self):
        """Fail (nothing is deployed) unless this export is whole and not smaller than the last good one."""
        if self.out_of_time:
            sys.exit("ERROR: ran out of time, so the export is incomplete. Nothing deployed.")
        if self.cap_hit or len(self.saved) >= MAX_FILES:
            sys.exit(f"ERROR: the {MAX_FILES} file limit was reached. Nothing deployed.")
        broken = [(u, e) for u, e in self.failed if e != "HTTP 404" and not e.startswith(("redirects off-site", "unsafe"))]
        if broken:
            sys.exit(f"ERROR: {len(broken)} URLs could not be fetched, e.g. {broken[0][1]} {broken[0][0]}. Nothing deployed.")
        self.pages = sum(1 for d in self.saved if d.endswith(".html") and not d.endswith("/feed/index.html")
                         and not d.endswith("/feed/atom/index.html"))
        last = 0
        if self.stats_url:
            status, _, body, final = self.fetch(self.stats_url + f"?t={int(time.time())}")
            if status == 200:
                try:
                    last = int(json.loads(body)["pages"])
                except (ValueError, KeyError, TypeError):
                    last = 0          # no earlier export there (e.g. the "Coming Soon" page)
            elif status != 404 and not (status == 0 and "Name or service not known" in final):
                sys.exit(f"ERROR: could not read the last build's page count ({status} {final}). Nothing deployed.")
        log(f"Pages: {self.pages} (last good build: {last or 'none'}); pictures from the cache: {self.cached}")
        if self.page_drop >= 0 and self.pages < last * (1 - self.page_drop / 100):
            sys.exit(f"ERROR: {self.pages} pages, but the last good build had {last}. Nothing deployed. "
                     "If the drop is intended, run the workflow with accept_fewer=yes.")
        with open(os.path.join(self.out, STATS_FILE), "w", encoding="utf-8") as f:
            json.dump({"pages": self.pages, "files": len(self.saved)}, f)

    def shrink_images(self):
        """Save the pictures listed in the site's images.txt (path, largest width, quality) again as
        smaller files under the same name and type. WordPress keeps the originals. A picture that is
        missing, can't be read or would not get smaller stays as it is."""
        path = os.path.join(self.site_dir, "images.txt")
        if not os.path.exists(path):
            return
        try:
            from PIL import Image
        except ImportError:
            log("WARNING: Pillow is not installed, so the pictures in images.txt keep their size")
            return
        import io
        for line in open(path, encoding="utf-8"):
            line = line.split("#")[0].split()
            if len(line) != 3:
                continue
            name, width, quality = line[0], int(line[1]), int(line[2])
            full = os.path.abspath(os.path.join(self.out, name.lstrip("/")))
            if not full.startswith(self.out + os.sep) or not os.path.isfile(full):
                log(f"WARNING: images.txt: {name} is not in this export")
                continue
            before = os.path.getsize(full)
            try:
                im = Image.open(full)
                kind, icc = im.format, im.info.get("icc_profile")
                if im.width > width:
                    im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
                buf = io.BytesIO()
                more = {"JPEG": {"progressive": True, "optimize": True}, "WEBP": {"method": 6}}[kind]
                im.save(buf, kind, quality=quality, **more, **({"icc_profile": icc} if icc else {}))
            except Exception as e:
                log(f"WARNING: images.txt: {name} left as it is ({e})")
                continue
            if len(buf.getvalue()) < before:
                with open(full, "wb") as f:
                    f.write(buf.getvalue())
            log(f"Picture {name}: {before // 1024} KB -> {os.path.getsize(full) // 1024} KB")

    SRCSET_RE = re.compile(r'(\s(?:data-)?srcset=")([^"]*)(")')

    def prune_broken_srcset(self):
        """Drop srcset candidates whose file WordPress answered 404 (e.g. an Elementor custom
        thumbnail recorded under the wrong path), so a browser never picks a broken image."""
        broken = {urllib.parse.urlsplit(u).path for u, e in self.failed if e == "HTTP 404"}
        if not broken:
            return
        fixed_files = dropped = 0
        for dest in list(self.saved):
            if not dest.endswith(".html"):
                continue
            try:
                with open(dest, encoding="utf-8") as f:
                    html = f.read()
            except (OSError, UnicodeDecodeError):
                continue
            count = 0

            def fix(m):
                nonlocal count
                keep = []
                for cand in m.group(2).split(","):
                    url = cand.strip().split(" ")[0]
                    if url and urllib.parse.unquote(urllib.parse.urlsplit(url).path) in broken:
                        count += 1
                        continue
                    keep.append(cand.strip())
                return m.group(1) + ", ".join(keep) + m.group(3)

            new = self.SRCSET_RE.sub(fix, html)
            if count:
                with open(dest, "w", encoding="utf-8") as f:
                    f.write(new)
                fixed_files += 1
                dropped += count
        if dropped:
            log(f"Removed {dropped} broken srcset entries from {fixed_files} pages")

    NF_CONT_RE = re.compile(r'(<div id="nf-form-([\w-]+)-cont"[^>]*>)\s*<div class="nf-loading-spinner">\s*</div>\s*</div>')
    NF_ANY_CONT_RE = re.compile(r'id="nf-form-([\w-]+)-cont"')
    NF_SIGNS = re.compile(rb"Backbone\.VERSION|Marionette|nfRadio|Backbone\.Radio")
    OTHER_PLUGIN_SIGNS = re.compile(rb"eael|elementorFrontend|EAEL|uc_|unlimited", re.I)
    SCRIPT_SRC_RE = re.compile(r'<script\b[^>]*\bsrc="([^"]+)"[^>]*>\s*</script>', re.I)

    def freeze_ninja_forms(self):
        """Serve Ninja Forms forms as plain HTML (sites/<site>/frozen-forms.json, the forms as
        Ninja Forms draws them) and drop the scripts only Ninja Forms needs (Backbone, Marionette,
        Ninja Forms' own), so visitors don't download and run them. The Web3Forms snippet sends
        the form. Only on pages where every Ninja Forms form has a frozen copy; other pages keep
        Ninja Forms. Regenerate the JSON with check.yml light_form=yes after changing a form."""
        path = os.path.join(self.site_dir, "frozen-forms.json")
        if not os.path.exists(path):
            return
        with open(path, encoding="utf-8") as f:
            frozen = {k[len("nf-form-"):-len("-cont")]: v for k, v in json.load(f).items()}
        nf_only = set()
        for dest in self.saved:
            if dest.endswith(".js"):
                try:
                    with open(dest, "rb") as f:
                        body = f.read()
                except OSError:
                    continue
                if self.NF_SIGNS.search(body) and not self.OTHER_PLUGIN_SIGNS.search(body):
                    nf_only.add(os.path.basename(dest))
        pages = 0
        for dest in list(self.saved):
            if not dest.endswith(".html"):
                continue
            try:
                with open(dest, encoding="utf-8") as f:
                    html = f.read()
            except (OSError, UnicodeDecodeError):
                continue
            ids = set(self.NF_ANY_CONT_RE.findall(html))
            if not ids or not ids <= frozen.keys():
                continue
            filled = set()

            def fill(m):
                filled.add(m.group(2))
                return m.group(1) + frozen[m.group(2)] + "</div>"
            html = self.NF_CONT_RE.sub(fill, html)
            if filled != ids:   # never drop Ninja Forms' scripts from a page whose form was not replaced
                log(f"WARNING: Ninja Forms: could not replace form {sorted(ids - filled)} in {os.path.relpath(dest, self.out)}; page left as it is")
                continue
            html = self.SCRIPT_SRC_RE.sub(
                lambda m: "" if posixpath.basename(urllib.parse.urlsplit(m.group(1)).path) in nf_only else m.group(0), html)
            with open(dest, "w", encoding="utf-8") as f:
                f.write(html)
            pages += 1
        log(f"Ninja Forms: plain HTML on {pages} pages; scripts dropped there: {', '.join(sorted(nf_only)) or 'none found'}")

    def add_plugin_chunks(self):
        """
        Page builders like Elementor load some scripts only when a page needs them
        (e.g. the drop-cap handler), so the crawler never sees those files. Fetch the
        official copy of each plugin at the same version from WordPress.org and add
        its on-demand script chunks. Premium plugins aren't on WordPress.org and are skipped.
        """
        import io
        import zipfile
        web_ext = {".js", ".mjs", ".css", ".json", ".woff", ".woff2", ".ttf", ".otf", ".eot",
                   ".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".ico"}
        for slug, versions in sorted(self.plugin_versions.items()):
            plugin_dir = os.path.join(self.out, "wp-content", "plugins", slug)
            if not os.path.isdir(plugin_dir):
                continue
            # Only the plugin folders the site actually uses (e.g. "assets"), never PHP
            top_dirs = {d for d in os.listdir(plugin_dir) if os.path.isdir(os.path.join(plugin_dir, d))}
            added = 0
            tried = []
            for ver in sorted(versions, reverse=True):
                status, _, body, final = self.fetch(f"{self.plugin_zip_base}{slug}.{ver}.zip", timeout=180, retries=3)
                if status != 200 or not body.startswith(b"PK"):
                    tried.append(f"{ver}: HTTP {status}" + (f" {final}" if status == 0 else ""))
                    continue
                try:
                    zf = zipfile.ZipFile(io.BytesIO(body))
                except zipfile.BadZipFile:
                    continue
                for name in zf.namelist():
                    if not name.startswith(slug + "/") or name.endswith("/"):
                        continue
                    rel = posixpath.normpath(name[len(slug) + 1:])
                    if rel.startswith("..") or rel.startswith("/"):
                        continue
                    if rel.split("/")[0] not in top_dirs:
                        continue
                    if posixpath.splitext(rel)[1].lower() not in web_ext:
                        continue
                    if len(self.saved) >= MAX_FILES:
                        log(f"WARNING: file cap {MAX_FILES} reached while adding plugin files")
                        break
                    dest = os.path.abspath(os.path.join(plugin_dir, rel))
                    if not dest.startswith(plugin_dir + os.sep) or os.path.exists(dest):
                        continue
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    raw = zf.read(name)
                    if posixpath.splitext(rel)[1].lower() in (".js", ".mjs", ".css", ".json", ".svg"):
                        raw = self.rewrite(raw.decode("utf-8", errors="replace")).encode("utf-8")
                    with open(dest, "wb") as f:
                        f.write(raw)
                    self.saved[dest] = f"{slug} {ver} (wordpress.org)"
                    added += 1
                log(f"Plugin files: {slug} {ver} -> added {added} on-demand files from {sorted(top_dirs)}")
                break
            else:
                log(f"Plugin files: {slug} not available on WordPress.org (premium or custom) - skipped [{'; '.join(tried)[:300]}]")

    LINK_RUN_RE = re.compile(r"(?:<link\b[^>]*>[ \t\r\n]*)+", re.I)
    LINK_TAG_ONE_RE = re.compile(r"<link\b[^>]*>", re.I)
    # The same, but a run may also hold inline <style> blocks (--merge-inline-css)
    CSS_RUN_RE = re.compile(r"(?:(?:<link\b[^>]*>|<style\b[^>]*>[^<]*</style>)[ \t\r\n]*)+", re.I)
    CSS_TAG_ONE_RE = re.compile(r"<link\b[^>]*>|<style\b[^>]*>[^<]*</style>", re.I)
    FONT_FACE_RE = re.compile(r"@font-face\s*\{([^}]*)\}", re.I)

    def _inline_css_for_merge(self, tag):
        """CSS of a plain inline <style> block that can move into the merged file, else None."""
        m = re.match(r"<style\b([^>]*)>([^<]*)</style>", tag, re.I)
        if not m or re.search(r"\s(?:media|data-no-merge|nonce)\b", m.group(1), re.I) or CSS_IMPORT_RE.search(m.group(2)):
            return None
        if any(not re.match(r"(?:[a-z][a-z0-9+.-]*:|/|#)", u.strip(), re.I) for _, u in CSS_URL_RE.findall(m.group(2))):
            return None                    # an address relative to the page would break in the merged file
        return m.group(2)

    def _css_file_for(self, tag):
        """Local file and root path for a plain, always-applied stylesheet link, else None."""
        if not re.search(r"""\brel=["']stylesheet["']""", tag, re.I):
            return None
        if re.search(r"\b(disabled|onload|data-no-merge)\b", tag, re.I):
            return None
        m = re.search(r"""\bmedia=["']([^"']*)["']""", tag, re.I)
        if m and m.group(1).strip().lower() not in ("", "all"):
            return None
        m = re.search(r"""\bhref=["']([^"']+)["']""", tag, re.I)
        if not m:
            return None
        u = urllib.parse.urlsplit(m.group(1).replace("&#038;", "&"))
        if u.netloc and u.netloc.lower() not in self.hosts and (not self.target or u.netloc.lower() != urllib.parse.urlsplit(self.target).netloc.lower()):
            return None
        path = urllib.parse.unquote(u.path)
        if not path.startswith("/") or not path.endswith(".css"):
            return None
        full = os.path.abspath(os.path.join(self.out, path.lstrip("/")))
        if not full.startswith(self.out + os.sep) or not os.path.isfile(full):
            return None
        return full, path

    CSS_REL_RE = re.compile(r"""url\(\s*(['"]?)([^'")]+?)\1\s*\)""", re.I)

    def _css_for_merge(self, full, path):
        css = open(full, encoding="utf-8", errors="replace").read()
        if CSS_IMPORT_RE.search(css):
            return None  # keep @import files as they are
        css = re.sub(r"@charset\s+[^;]+;", "", css, flags=re.I)
        css = re.sub(r"/\*#\s*sourceMappingURL=[^*]*\*/", "", css)
        base = posixpath.dirname(path)

        def fix(m):
            q, u = m.group(1), m.group(2).strip()
            if re.match(r"^(?:[a-z][a-z0-9+.-]*:|//|/|#)", u, re.I):
                return m.group(0)
            return f"url({q}{posixpath.normpath(posixpath.join(base, u))}{q})"
        return self.CSS_REL_RE.sub(fix, css)

    def merge_blocking_css(self):
        """Merge each run of neighbouring plain stylesheet links in <head> into one file (same order,
        so the cascade is unchanged). Fewer render-blocking requests; design stays identical."""
        out_dir = os.path.join(self.out, "assets-css")
        run_re, one_re = ((self.CSS_RUN_RE, self.CSS_TAG_ONE_RE) if self.merge_inline_css
                          else (self.LINK_RUN_RE, self.LINK_TAG_ONE_RE))
        before = after = pages = 0
        for root, _, files in os.walk(self.out):
            for name in files:
                if not name.endswith(".html"):
                    continue
                fp = os.path.join(root, name)
                html = open(fp, encoding="utf-8", errors="replace").read()
                head_end = html.lower().find("</head>")
                if head_end < 0:
                    continue
                head, rest = html[:head_end], html[head_end:]
                n = [0]

                def do_run(m):
                    tags = one_re.findall(m.group(0))
                    groups, cur = [], []

                    def close():
                        if any(t[:5].lower() == "<link" for t, _ in cur):
                            groups.append(list(cur))
                        else:                  # only inline styles: they stay in the page
                            groups.extend(t for t, _ in cur)
                        cur.clear()

                    for t in tags:
                        if t[:6].lower() == "<style":
                            css = self._inline_css_for_merge(t)
                        else:
                            f = self._css_file_for(t)
                            css = self._css_for_merge(*f) if f else None
                        if css is None:
                            close()
                            groups.append(t)
                        else:
                            cur.append((t, css))
                    close()
                    res = []
                    for g in groups:
                        if isinstance(g, str):
                            res.append(g)
                        elif len(g) == 1:
                            res.append(g[0][0])
                        else:
                            body = "\n".join(c for _, c in g)
                            if self.merge_inline_css:
                                # Show text in a fallback font while fonts load (LiteSpeed's font-display setting)
                                body = self.FONT_FACE_RE.sub(
                                    lambda f: f.group(0) if "font-display" in f.group(1).lower()
                                    else "@font-face{font-display:swap;" + f.group(1) + "}", body)
                            h = __import__("hashlib").sha1(body.encode("utf-8")).hexdigest()[:12]
                            os.makedirs(out_dir, exist_ok=True)
                            with open(os.path.join(out_dir, h + ".css"), "w", encoding="utf-8") as f:
                                f.write(body)
                            n[0] += len(g)
                            res.append(f"<link rel='stylesheet' id='merged-css-{h}' href='{self.target}/assets-css/{h}.css' media='all' />")
                    return "\n".join(res) + "\n"

                new_head = run_re.sub(do_run, head)
                if new_head != head:
                    pages += 1
                    before += n[0]
                    after += len(re.findall(r"id='merged-css-", new_head)) - len(re.findall(r"id='merged-css-", head))
                    with open(fp, "w", encoding="utf-8") as f:
                        f.write(new_head + rest)
        log(f"Merged CSS: {pages} pages, {before} stylesheet links combined into {after} files")

    def defer_scripts(self):
        pages = 0
        for root, _, files in os.walk(self.out):
            for name in files:
                if not name.endswith(".html"):
                    continue
                fp = os.path.join(root, name)
                with open(fp, encoding="utf-8", errors="replace") as f:
                    html = f.read()
                new = defer_script_tags(html, self.defer_js)
                if new != html:
                    pages += 1
                    with open(fp, "w", encoding="utf-8") as f:
                        f.write(new)
        log(f"Deferred scripts ({self.defer_js}): {pages} pages")

    def write_404(self):
        # A published page at /page-not-found/ is the site's own 404 design; otherwise the theme's.
        url = self.source + "/page-not-found/"
        status, _, body, final = self.fetch_page(url)
        own = status == 200 and bool(body) and final.rstrip("/") == url.rstrip("/")
        if not own:
            url = self.source + "/__static-export-404-check__/"
            status, _, body, _ = self.fetch_page(url)
        if (own or status == 404) and body:
            raw = self.strip_page_query(body.decode("utf-8", errors="replace"))
            if self.drop_emoji:
                raw = drop_emoji_scripts(raw)
            # The 404 page can use files no other page does (e.g. its own combined CSS):
            # fetch them, and what they link to, two levels deep.
            todo = self.extract(raw, url, "html")
            for _ in range(2):
                nxt = []
                for link in todo:
                    if link not in self.seen:
                        self.seen.add(link)
                        _, links, err = self.process(link)
                        if err:
                            self.failed.append((link, err))
                        nxt += links
                todo = nxt
            text = self.rewrite(raw)
            with open(os.path.join(self.out, "404.html"), "w", encoding="utf-8") as f:
                f.write(text)
        else:
            log(f"WARNING: no 404.html written: {url} answered {status}, not 404 (a 'redirect 404s to the homepage' "
                "setting?). Pages then serves the homepage with 200 for every unknown URL.")

    def write_extras(self):
        lines = []
        # Hand-kept redirects (e.g. copied from Rank Math) come first so they win.
        manual = os.path.join(self.site_dir, "redirects.txt")
        if os.path.exists(manual):
            with open(manual, encoding="utf-8") as f:
                for ln in f:
                    ln = ln.strip()
                    if ln and not ln.startswith("#"):
                        lines.append(ln)
            log(f"Redirects from {manual}: {len(lines)}")
        taken = {ln.split()[0] for ln in lines}
        lines += [f"{a} {b} 301" for a, b in sorted(self.redirects.items())
                  if a != b and a not in taken]
        if lines:
            with open(os.path.join(self.out, "_redirects"), "w", encoding="utf-8") as f:
                f.write("\n".join(lines[:2000]) + "\n")
        # Hand-kept files served as they are (sites/<site>/static/), e.g. prenupindia's disclaimer popup
        static_dir = os.path.join(self.site_dir, "static")
        if os.path.isdir(static_dir):
            for root, _, files in os.walk(static_dir):
                for name in files:
                    src = os.path.join(root, name)
                    dest = os.path.join(self.out, os.path.relpath(src, static_dir))
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    shutil.copyfile(src, dest)
                    log(f"Static file: {os.path.relpath(dest, self.out)}")
        robots = os.path.join(self.site_dir, "robots.txt")
        if os.path.exists(robots):  # hand-kept robots.txt (content signals) replaces WordPress's
            with open(robots, encoding="utf-8") as src, \
                 open(os.path.join(self.out, "robots.txt"), "w", encoding="utf-8") as dst:
                dst.write(src.read())
            log(f"robots.txt: using {robots}")
        # Browser caching. Theme/plugin/core files keep their ?ver= in links, so a new
        # version gets a new URL. Elementor's per-page CSS is left on Cloudflare's default.
        month = "  Cache-Control: public, max-age=2592000\n"
        rules = ["/wp-content/uploads/*\n" + month,
                 "/wp-content/plugins/*\n" + month,
                 "/wp-content/themes/*\n" + month,
                 "/wp-includes/*\n" + month,
                 "/wp-content/uploads/elementor/css/*\n  ! Cache-Control\n",
                 # Merged CSS is named by a hash of its content, so it can be cached for good
                 "/assets-css/*\n  Cache-Control: public, max-age=31536000, immutable\n",
                 # Let the WordPress editor (on its own address) use the site's fonts
                 "/*.woff2\n  Access-Control-Allow-Origin: *\n",
                 "/*.woff\n  Access-Control-Allow-Origin: *\n",
                 "/*.ttf\n  Access-Control-Allow-Origin: *\n"]
        if self.strict:  # feeds are saved as index.html: say what they are
            rss = "  ! Content-Type\n  Content-Type: application/rss+xml; charset=utf-8\n"
            rules += ["/feed/\n" + rss, "/*/feed/\n" + rss]
        hints = self.early_hint_links() if self.early_hints else []
        if hints:  # Cloudflare turns these Link headers into 103 Early Hints for the home page
            rules.append("/\n" + "".join(f"  Link: {h}\n" for h in hints))
            log(f"Early Hints: {len(hints)} Link headers on /")
        if self.noindex:
            rules.insert(0, "/*\n  X-Robots-Tag: noindex\n")
        rules += self.write_essay_feed()
        with open(os.path.join(self.out, "_headers"), "w", encoding="utf-8") as f:
            f.write("\n".join(rules))

    def write_essay_feed(self):
        """sites/<site>/essay-feed.txt names an origin that may read /latest-essay.json: the essay on the
        home page's cover (title, summary, writer, address, drawing or picture). Returns the _headers rule."""
        flag = os.path.join(self.site_dir, "essay-feed.txt")
        home = os.path.join(self.out, "index.html")
        if not (os.path.exists(flag) and os.path.exists(home)):
            return []
        with open(flag, encoding="utf-8") as f:
            origin = f.read().strip()
        with open(home, encoding="utf-8", errors="replace") as f:
            essay = essay_from_home(f.read())
        if not essay:
            log("WARNING: no cover found on the home page; latest-essay.json not written")
            return []
        with open(os.path.join(self.out, "latest-essay.json"), "w", encoding="utf-8") as f:
            json.dump(essay, f, ensure_ascii=False)
        log("Wrote latest-essay.json")
        return [f"/latest-essay.json\n  Access-Control-Allow-Origin: {origin}\n  Cache-Control: no-cache\n"]

    def early_hint_links(self):
        """Link headers for the home page, copied from tags it already has in <head>: the
        hand-written image preloads (hero) and the merged stylesheets. Same files, earlier."""
        path = os.path.join(self.out, "index.html")
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8", errors="replace") as f:
            head = f.read().split("</head>", 1)[0]
        def attr(tag, name):
            m = re.search(r'\b' + name + r'=["\']([^"\']*)["\']', tag, re.I)
            return m.group(1) if m else ""
        out = []
        for tag in re.findall(r"<link\b[^>]*>", head, re.I):
            rel, href = attr(tag, "rel").lower(), attr(tag, "href")
            href = re.sub(r"^https?://[^/]+", "", href)
            if not href.startswith("/") or any(c in href for c in '<> ;,"'):
                continue
            if rel == "preload" and attr(tag, "as") == "image":
                parts = [f"<{href}>", "rel=preload", "as=image"]
                for k in ("type", "media"):
                    if attr(tag, k):
                        parts.append(f'{k}="{attr(tag, k)}"')
                if attr(tag, "fetchpriority"):
                    parts.append(f'fetchpriority={attr(tag, "fetchpriority")}')
                out.append("; ".join(parts))
            elif rel == "preload" and attr(tag, "as") == "font" and href.endswith(".woff2"):
                out.append(f'<{href}>; rel=preload; as=font; type="font/woff2"; crossorigin')
            elif rel == "stylesheet" and href.startswith(("/assets-css/", "/wp-content/litespeed/css/", "/wp-content/cache/wpo-minify/")):
                out.append(f"<{href}>; rel=preload; as=style")
        return out[:20]

    def report(self):
        log("")
        log(f"Saved files: {len(self.saved)}")
        log(f"Redirects recorded: {len(self.redirects)}")
        log(f"Failed URLs: {len(self.failed)}")
        with open(os.path.join(self.out, ".export-failures.txt"), "w", encoding="utf-8") as f:
            for u, e in self.failed:
                f.write(f"{e}\t{u}\n")
        counts = {}
        for _, e in self.failed:
            counts[e] = counts.get(e, 0) + 1
        for e, n in sorted(counts.items(), key=lambda kv: -kv[1])[:10]:
            log(f"  {n:5d} x {e}   e.g. {', '.join(self.reason_examples.get(e, [])[:3])}")
        if self.out_of_time:
            log("NOTE: the crawl stopped at the time budget, so this export is incomplete.")
        if not self.home_ok:
            sys.exit("ERROR: the home page could not be exported; nothing deployed.")
        if len(self.saved) < self.min_files:
            sys.exit(f"ERROR: only {len(self.saved)} files exported (minimum {self.min_files}); the server probably "
                     "answered with a firewall/challenge page. Nothing deployed; the current site stays as it is.")


def essay_from_home(page):
    """The cover of The Cover theme (indus-cover, idc_cover in inc/render.php) as plain data."""
    m = re.search(r'<section class="cover[^"]*"([^>]*)>(.*?)</section>', page, re.S)
    if not m:
        return None
    attrs, body = m.groups()
    def text(pattern):
        x = re.search(pattern, body, re.S)
        return html.unescape(re.sub(r"<[^>]+>", "", x.group(1))).strip() if x else ""
    def script(ident):
        x = re.search(r'<script\b[^>]*\bid="' + ident + r'-js"[^>]*\bsrc="([^"]+)"', page)
        return html.unescape(x.group(1)) if x else ""
    link = re.search(r'<a href="([^"]+)"><span class="lines">([^<]*)', body)
    minutes = re.search(r"(\d+) minute", link.group(2)) if link else None
    ground = re.search(r"--cv:(#[0-9a-fA-F]{3,8})", attrs)
    essay = {"title": text(r"<h1[^>]*>(.*?)</h1>"), "summary": text(r"<p>(.*?)</p>"), "writer": text(r'<p class="by">(.*?)</p>'),
             "minutes": int(minutes.group(1)) if minutes else 0, "url": html.unescape(link.group(1)) if link else "",
             "ground": ground.group(1) if ground else "#7a1530"}
    canvas = re.search(r"<canvas\b([^>]*)>", body)
    img = re.search(r"<img\b[^>]*>", body)
    if canvas and 'class="flw"' in canvas.group(1):
        essay["art"] = {"kind": "special", "js": script(r"idc-draw-[a-z0-9-]+")}
    elif canvas:
        data = {k: html.unescape(v) for k, v in re.findall(r'data-([a-z]+)="([^"]*)"', canvas.group(1))}
        essay["art"] = {"kind": "drawn", "js": script("idc-covers"), "data": data}
    elif img:
        src = re.search(r'\ssrc="([^"]+)"', img.group(0))
        dye = re.search(r"url\(#(dye-[a-z]+)\)", img.group(0))
        tables = []
        if dye:
            flt = re.search(r'<filter id="' + dye.group(1) + r'".*?</filter>', page, re.S)
            tables = re.findall(r'tableValues="([0-9. ]+)"', flt.group(0)) if flt else []
        essay["art"] = {"kind": "photo", "img": html.unescape(src.group(1)) if src else "", "dye": tables}
    return essay if essay["title"] and essay["url"] else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="WordPress address to crawl, e.g. https://example.com")
    ap.add_argument("--target", default="", help="Address links should point to; empty = root-relative")
    ap.add_argument("--out", default="site")
    ap.add_argument("--noindex", default="true", help="true = add X-Robots-Tag: noindex (test deploys)")
    ap.add_argument("--site-dir", default="", help="Folder with this site's redirects.txt, robots.txt, extra-urls.txt (default scripts/)")
    ap.add_argument("--extra", default="", help="File of extra paths/URLs to fetch (default <site-dir>/extra-urls.txt)")
    ap.add_argument("--min-files", type=int, default=100,
                    help="Refuse to finish (so nothing is deployed) if fewer files than this were exported")
    ap.add_argument("--replace", action="append", default=[], metavar="OLD=NEW",
                    help="Fix text before crawling, e.g. an old host left in the content (repeatable)")
    ap.add_argument("--merge-css", action="store_true",
                    help="Merge neighbouring stylesheet links in <head> into one hashed file per run (fewer render-blocking requests)")
    ap.add_argument("--merge-inline-css", action="store_true",
                    help="With --merge-css: also take in the inline <style> blocks between those links, and add font-display: swap")
    ap.add_argument("--defer-js", choices=["external", "all"], default="",
                    help="Defer scripts: 'external' = script files only, 'all' = inline scripts too, in the same order")
    ap.add_argument("--drop-emoji", action="store_true", help="Remove WordPress's emoji fallback script and styles")
    ap.add_argument("--page-query", default="",
                    help="QUERY or QUERY@MARK: added when fetching pages (only while the home page contains MARK), "
                         "e.g. LSCWP_CTRL=before_optm@litespeed so an active caching plugin leaves them alone")
    ap.add_argument("--early-hints", action="store_true",
                    help="Send the home page's hero preloads and merged CSS as Link headers (Cloudflare Early Hints)")
    ap.add_argument("--max-minutes", type=float, default=25, help="Stop crawling after this long and deploy what was exported")
    ap.add_argument("--plugin-zip-base", default="https://downloads.wordpress.org/plugin/",
                    help="Where to download official plugin zips for on-demand script chunks")
    ap.add_argument("--strict", action="store_true",
                    help="For large sites: deploy nothing unless the export is complete; leave out article and tag feeds")
    ap.add_argument("--workers", type=int, default=WORKERS, help="Fetches at a time")
    ap.add_argument("--cache-dir", default="", help="Keep uploaded pictures here between builds and fetch only new ones")
    ap.add_argument("--reuse-dir", default="", help="With --strict: keep pages here and, next time, read only what changed")
    ap.add_argument("--full", action="store_true", help="With --reuse-dir: read every page again")
    ap.add_argument("--stats-url", default="", help="With --strict: the last good build's build-stats.json")
    ap.add_argument("--page-drop", type=float, default=1.0,
                    help="With --strict: percent of pages a build may lose before it fails; -1 = any")
    a = ap.parse_args()

    site_dir = os.path.abspath(a.site_dir) if a.site_dir else os.path.dirname(os.path.abspath(__file__))
    extra_file = a.extra or os.path.join(site_dir, "extra-urls.txt")
    extra = []
    if os.path.exists(extra_file):
        with open(extra_file, encoding="utf-8") as f:
            extra = [l.strip() for l in f if l.strip() and not l.lstrip().startswith("#")]
    replaces = []
    for r in a.replace:
        if "=" not in r:
            sys.exit(f"--replace needs OLD=NEW, got {r!r}")
        old, new = r.split("=", 1)
        if old:
            replaces.append((old, new))

    Exporter(a.source, a.target, a.out, a.noindex.lower() in ("1", "true", "yes"), extra, a.max_minutes,
             a.plugin_zip_base, site_dir, replaces, a.min_files, a.merge_css, a.early_hints,
             a.merge_inline_css, a.defer_js, a.drop_emoji, a.page_query,
             a.strict, a.workers, a.cache_dir, a.stats_url, a.page_drop, a.reuse_dir, a.full).run()


if __name__ == "__main__":
    main()
