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
import concurrent.futures
import os
import posixpath
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "WP-Static-Export/1.0 (+GitHub Actions)"
MAX_FILES = 18000          # Cloudflare Pages free plan allows 20,000
WORKERS = 4                # gentle on shared hosting
TIMEOUT = 40
RETRIES = 2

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
    r"""(?:href|src|srcset|poster|action|content|data-[\w-]+)\s*=\s*(["'])(.*?)\1""",
    re.IGNORECASE | re.DOTALL,
)
CSS_URL_RE = re.compile(r"""url\(\s*(['"]?)([^'")]+?)\1\s*\)""", re.IGNORECASE)
CSS_IMPORT_RE = re.compile(r"""@import\s+(['"])([^'"]+)\1""", re.IGNORECASE)
LOC_RE = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.IGNORECASE)
XSL_RE = re.compile(r"""<\?xml-stylesheet[^>]*href=["']([^"']+)["']""", re.IGNORECASE)


def log(*a):
    print(*a, flush=True)


class Exporter:
    def __init__(self, source, target, out, noindex, extra_urls):
        src = source.rstrip("/")
        p = urllib.parse.urlsplit(src)
        if p.scheme not in ("http", "https") or not p.netloc:
            sys.exit(f"--source must be a full URL, got {source!r}")
        self.source = src
        self.host = p.netloc.lower()
        self.bare_host = self.host[4:] if self.host.startswith("www.") else self.host
        self.hosts = {self.bare_host, "www." + self.bare_host}
        self.target = target.rstrip("/")
        self.out = os.path.abspath(out)
        self.noindex = noindex
        self.extra_urls = extra_urls

        self.seen = set()          # normalised URLs already queued
        self.saved = {}            # local path -> source URL
        self.failed = []           # (url, reason)
        self.redirects = {}        # path -> path (pages only)
        self.home_ok = False

    # ---------- URL helpers ----------

    def normalise(self, raw, base):
        """Return an absolute same-site URL (no fragment), or None."""
        if not raw:
            return None
        raw = raw.strip().replace("\\/", "/").replace("&amp;", "&")
        if raw.startswith(("data:", "mailto:", "tel:", "javascript:", "#", "about:", "blob:")):
            return None
        if "{{" in raw or "${" in raw or "<" in raw:
            return None
        try:
            url = urllib.parse.urljoin(base, raw)
            p = urllib.parse.urlsplit(url)
        except ValueError:
            return None
        if p.scheme not in ("http", "https"):
            return None
        if p.netloc.lower() not in self.hosts:
            return None
        path = p.path or "/"
        if any(path.startswith(s) for s in SKIP_PREFIXES):
            return None
        ext = posixpath.splitext(path)[1].lower()
        query = p.query
        if ext in ASSET_EXT:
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

    def fetch(self, url):
        last = None
        for attempt in range(RETRIES + 1):
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                    return r.status, r.headers.get("Content-Type", ""), r.read(), r.geturl()
            except urllib.error.HTTPError as e:
                body = e.read() if e.code == 404 else b""
                return e.code, e.headers.get("Content-Type", "") if e.headers else "", body, url
            except Exception as e:  # network hiccup: retry
                last = e
                time.sleep(1.5 * (attempt + 1))
        return 0, "", b"", f"{url} ({last})"

    # ---------- link extraction ----------

    def extract(self, text, base, kind):
        found = set()

        def add(raw):
            u = self.normalise(raw, base)
            if u:
                found.add(u)

        if kind in ("html", "svg"):
            for _, val in ATTR_RE.findall(text):
                if "," in val and re.search(r"\s\d+[wx]\s*(,|$)", val):   # srcset
                    for part in val.split(","):
                        add(part.strip().split(" ")[0])
                else:
                    add(val)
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

    # ---------- processing one URL ----------

    def process(self, url):
        status, ctype, body, final = self.fetch(url)
        if status == 0:
            return url, [], f"network error: {final}"
        if status >= 400:
            return url, [], f"HTTP {status}"

        ctype = ctype.split(";")[0].strip().lower()
        path_ext = posixpath.splitext(urllib.parse.urlsplit(url).path)[1].lower()
        is_page = ctype == "text/html" or (not path_ext and "html" in ctype)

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

        links = []
        if kind != "binary":
            text = body.decode("utf-8", errors="replace")
            links = self.extract(text, url, kind)
            keep_absolute = kind == "xml" or url.endswith("/robots.txt")
            if not (keep_absolute and self.target == ""):
                text = self.rewrite(text)
            body = text.encode("utf-8")

        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(body)
        self.saved[dest] = url
        if url.rstrip("/") == self.source or urllib.parse.urlsplit(url).path in ("", "/"):
            self.home_ok = True
        return url, links, None

    # ---------- main loop ----------

    def run(self):
        os.makedirs(self.out, exist_ok=True)
        seeds = ["/", "/robots.txt", "/sitemap_index.xml", "/sitemap.xml", "/favicon.ico"] + self.extra_urls
        frontier = []
        for s in seeds:
            u = self.normalise(s, self.source + "/")
            if u and u not in self.seen:
                self.seen.add(u)
                frontier.append(u)

        round_no = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
            while frontier:
                round_no += 1
                log(f"Round {round_no}: fetching {len(frontier)} URLs ({len(self.saved)} saved so far)")
                nxt = []
                for url, links, err in pool.map(self.process, frontier):
                    if err:
                        self.failed.append((url, err))
                        continue
                    for l in links:
                        if l not in self.seen:
                            self.seen.add(l)
                            nxt.append(l)
                if len(self.saved) + len(nxt) > MAX_FILES:
                    log(f"WARNING: file cap {MAX_FILES} reached; stopping crawl")
                    nxt = nxt[: max(0, MAX_FILES - len(self.saved))]
                frontier = nxt

        self.write_404()
        self.write_extras()
        self.report()

    def write_404(self):
        status, _, body, _ = self.fetch(self.source + "/__static-export-404-check__/")
        if status == 404 and body:
            text = self.rewrite(body.decode("utf-8", errors="replace"))
            with open(os.path.join(self.out, "404.html"), "w", encoding="utf-8") as f:
                f.write(text)

    def write_extras(self):
        lines = [f"{a} {b} 301" for a, b in sorted(self.redirects.items()) if a != b]
        if lines:
            with open(os.path.join(self.out, "_redirects"), "w", encoding="utf-8") as f:
                f.write("\n".join(lines[:2000]) + "\n")
        if self.noindex:
            with open(os.path.join(self.out, "_headers"), "w", encoding="utf-8") as f:
                f.write("/*\n  X-Robots-Tag: noindex\n")

    def report(self):
        log("")
        log(f"Saved files: {len(self.saved)}")
        log(f"Redirects recorded: {len(self.redirects)}")
        log(f"Failed URLs: {len(self.failed)}")
        with open(os.path.join(self.out, ".export-failures.txt"), "w", encoding="utf-8") as f:
            for u, e in self.failed:
                f.write(f"{e}\t{u}\n")
        for u, e in self.failed[:60]:
            log(f"  {e}  {u}")
        if not self.home_ok:
            sys.exit("ERROR: the home page could not be exported; nothing deployed.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="WordPress address to crawl, e.g. https://example.com")
    ap.add_argument("--target", default="", help="Address links should point to; empty = root-relative")
    ap.add_argument("--out", default="site")
    ap.add_argument("--noindex", default="true", help="true = add X-Robots-Tag: noindex (test deploys)")
    ap.add_argument("--extra", default="scripts/extra-urls.txt", help="File of extra paths/URLs to fetch")
    a = ap.parse_args()

    extra = []
    if os.path.exists(a.extra):
        with open(a.extra, encoding="utf-8") as f:
            extra = [l.strip() for l in f if l.strip() and not l.lstrip().startswith("#")]

    Exporter(a.source, a.target, a.out, a.noindex.lower() in ("1", "true", "yes"), extra).run()


if __name__ == "__main__":
    main()
