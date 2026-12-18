# ankurborwankar.com → Cloudflare Pages: migration record

Reconstructed on 12 Dec 2026 from this repo's commit history and the notes given at the
start of the dictummedia.com move. Details not recorded at the time are marked *unknown*.

## Timeline (Dec 2026)

- **10 Dec** – Pipeline built: `scripts/mirror.py` (crawler, `_redirects`, `_headers`, robots),
  `deploy.yml` (wrangler pages deploy to project `ankurborwankar`), page check comparing live
  WordPress with the copy. Exporter fixes: ignore Performance Lab `data-od-xpath` labels, follow
  only address-like attributes, fetch plugins' on-demand chunks/assets from WordPress.org.
  Active Rank Math redirects copied into `scripts/redirects.txt`.
- **11 Dec** – Hand-kept `robots.txt` with content signals (AI-training opt-out for
  Google-Extended and Applebot-Extended), corrected Person schema, browser-caching `_headers`,
  Lighthouse workflow. **Go-live**: export from `wp.ankurborwankar.com`, publish as
  `ankurborwankar.com`, indexable (repo variables `SOURCE_URL`, `TARGET_BASE`, `NOINDEX`).
  CORS `Access-Control-Allow-Origin *` on fonts so the WordPress editor at wp. shows the right fonts.
- **12 Dec** – Image audit workflow; Lighthouse output extended (console errors, LCP phases).

## Setup

| Thing | Value |
|---|---|
| Static site | https://ankurborwankar.com (Pages project `ankurborwankar`, www → root) |
| WordPress | https://wp.ankurborwankar.com (cPanel subdomain, folder `public_html/ankurborwankar.com`, noindex) |
| DNS | Cloudflare (registrar Hostinger) |
| Deploy trigger | `wordpress/trigger-snippet.php` in WPCode (no payload → `site=ankurborwankar`) |
| Web Analytics | Cloudflare, JS snippet on ankurborwankar.pages.dev + 2 hostnames |
| AI Crawl Control | nothing blocked, Bot Preference Sync off |

## Lessons recorded from this move (applied to dictummedia.com)

- Clear the Elementor and WP-Optimize caches before every rebuild: stale cache served missing CSS.
- Elementor via Easy MCP: `wp_update_page_layout` set_fields can't write image or link fields;
  use set_image with an attachment ID. Background images can't point to a sub-size: upload the
  sub-size as its own attachment first.
- Easy MCP: `wp_cli_run` refuses plugin commands, config and db query; the site-wide cache
  clear has a 5-minute cooldown; many image edits in parallel caused Bad Gateway/403 → one at a time.
- Defer-scripts experiments with Elementor caused text jumping (CLS); don't repeat.
- Some internet providers kept using the old nameservers and got redirected to wp. → also point
  the old zone's A records at Cloudflare (TTL 300) at the switch.
- Optimization Detective (and related plugins) were deactivated after the move *(which others: unknown)*.

## 18 Dec 2026 – PageSpeed "Render-blocking requests" (est. 720 ms)

- Cause: ~32 stylesheet links in `<head>` (Elementor widget CSS, Kadence, UAE/HFE, Essential Addons,
  FooGallery, 6 local Google-font CSS files) plus jQuery and Elementor scripts. Zaraz is injected at the
  edge, adds no tag to the HTML and is not in the audit. Elementor "Inline Font Icons" was already on;
  Optimized Markup / Optimized CSS Files (alpha) are off on purpose (markup changes risk the design).
- Fix: `mirror.py --merge-css` (32 links → 4). Script defer was NOT touched (CLS lesson above).
- Not done: fonts (Open Sans, Nunito, Barlow Condensed, Montserrat, Roboto, Roboto Slab) – owner said leave.
- Check after deploy: run `lighthouse.yml` for https://ankurborwankar.com/ (mobile), and `check.yml`.
- Experiments NOT promoted (branch `perf/preview-experiments`): `--perf` (inline-style merge, font preloads,
  deferred jQuery chain) and a css-only variant, tested on a Pages preview (`deploy.yml` inputs `branch`, `perf`).
  Mobile Lighthouse 67 / 66 vs 73 live; lab runs vary a lot (45-93), so no clear win.
- Desktop hero: section b6963bb uses `3.avif`; the section 817a1f9 (PNG background) is hidden on desktop.
  The old preload snippet fetched `3.jpg` (239 KB) as well as `3.avif`. Fixed snippet: `wordpress/ankurborwankar/hero-preload-snippet.php`
  (owner pastes it into WPCode, id 37335).
