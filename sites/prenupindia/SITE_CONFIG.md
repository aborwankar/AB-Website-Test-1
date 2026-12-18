# SITE_CONFIG: prenupindia.com

Context for people and AI assistants working on this site. Verify before relying on it.
Last updated 18 Dec 2026. Shared setup: `docs/SITES-CONTEXT.md`.

## Setup
| Item | Value |
|---|---|
| Public site | https://prenupindia.com (served by Cloudflare Pages project `prenupindia`) |
| Edited in | WordPress + Elementor at wp.prenupindia.com |
| Build | `deploy.yml` runs `scripts/mirror.py` (settings in `sites/prenupindia/site.env`, `LIVE=true`) |
| Publish | Publishing in WordPress triggers the WPCode deploy snippet, live ~5 min later |
| Per-site files | `sites/prenupindia/` (redirects, robots, `_routes.json`, `functions/`), `wordpress/prenupindia/` (WPCode snippets) |
| Stack seen on the live HTML (18 Dec 2026) | WordPress 7.2, Elementor 4.4.3, LiteSpeed Cache (combined CSS and JS), Performance Lab plugins |

Note: confirmed 18 Dec 2026 that prenupindia.com is served by Cloudflare Pages (`site.env` `LIVE=true`; `prenupindia.pages.dev` matches the live HTML). `docs/SITES-CONTEXT.md` updated to match.

## Rules
- Ask before deleting anything. Keep the design unchanged.
- Snippets carry their WPCode title at the top; the owner pastes them into WordPress.
- Never handle passwords, tokens or keys.
- No changes to WordPress, Cloudflare or this repo's deploy without the owner's go-ahead.

## Known issues and decisions
- **Anchors:** home hero "Create Prenup" button should scroll to `#prenup-scroll` (Prenup Packages section). Other `#` anchors may have broken in the migration; see earlier thread.
- **PageSpeed (18 Dec 2026), render-blocking 1,280 ms est.:**
  - `/wp-content/litespeed/css/968112bb….css` (103 KiB, LiteSpeed combined CSS, blocking).
  - `/wp-includes/js/jquery/jquery.min.js` (31.5 KiB, blocking in head).
  - LiteSpeed settings (read-only check): CSS combine, CSS async, UCSS and JS defer are on. `jquery.min.js` and `jquery.js` are in the JS defer exclusions, so jQuery core is not deferred.
  - LiteSpeed critical/unused CSS generation (QUIC.cloud) is out of free monthly quota, so CSS stays blocking.
  - Options: remove jQuery from the defer exclusions and test; apply the CSS async and jQuery defer step in the static build (`mirror.py`) instead of LiteSpeed; or wait for the quota reset or upgrade.
