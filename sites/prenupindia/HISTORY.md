# HISTORY: prenupindia.com

Dated records and replaced wording, moved on 25 Dec 2026. Old entries may be out of date; `SITE_CONFIG.md` is current.

Closed (no open actions): PageSpeed, LiteSpeed and critical CSS, including the 17 Jan 2027 reminder.

## Changes made 27 Dec 2026
- 9380: viewport tag now printed before the hero preloads.
- 10059 (new): Hello Elementor's second meta description switched off; Rank Math's stays. Undo: switch 10059 off.
- 10062 (new): package prices added to the home page schema; SearchAction removed, as the static site has no search. Undo: switch 10062 off.
- Home page (49): empty H6 removed, "Who Should Get a Prenup?" is now bold text, 18 links point straight at their final addresses. Undo: revision 10061.
- Home page FAQ schema now comes from the visible accordion (Elementor's FAQ Schema setting). Snippet 9401 switched off and the hidden schema widget 92aefc2 removed. Undo: switch 9401 on and turn the setting off, or restore revision 10063.
- Popup opens at its heading with both buttons always visible (`pi-disclaimer.js`, 9405 loads `?v=3`); logo PNG served as WebP through `EXTRA_REPLACES` (PR 81).
- Alt text added to images 503, 504, 505 and 6556. Teej (1491) Rank Math description reworded.

## Changes made 18 Dec 2026
- LiteSpeed `optm-js_defer_exc`: removed `jquery.js`, `jquery.min.js` (jQuery core now deferred). Old list: `jquery.js, jquery.min.js, gtm.js, analytics.js`. Undo: put them back under LiteSpeed JS Deferred Excludes.
- Deactivated ElementsKit Lite and Unlimited Elements on wp. (0 of 39 public pages used them; before/after renders of 10 pages matched). Combined CSS 103.1 KiB -> ~90.5 KiB over the wire. Undo: reactivate in WordPress, then deploy.
- Deployed via `deploy.yml` site=prenupindia (runs 50225457606, 50235871547).
- Not merged: branch `claude/prenupindia-async-css` (async CSS without critical CSS flashes unstyled content).
- Open: turn on LiteSpeed CCSS/UCSS after the QUIC.cloud quota resets (reminder 17 Jan 2027). Other ideas: trim Essential Addons to Ninja Forms + Post Grid, drop unused Roboto/Roboto Slab, turn off Cloudflare Web Analytics and Email Obfuscation if unused.

## 18 Dec 2026 (later)
- Essential Addons: turned off 43 unused elements on wp. (kept Post Grid, Ninja Form, Post Duplicator). Old list: `sites/prenupindia/eael-settings-before-2026-12-18.json`. Result: pages identical; combined CSS size unchanged (EA CSS was already limited to what pages use), so little or no gain. Undo: `wp option update eael_save_settings '<json from file>' --format=json`, then clear LiteSpeed + Elementor caches.
- Font preload snippet written to `wordpress/prenupindia/font-preload-snippet.php` (Rammetto One, Karla 800, Montserrat latin files, front page only). The assistant could not create WPCode snippets (needs a person's approval); the owner pastes it into WPCode, then deploys.
- Cloudflare Web Analytics left on (owner decision).

## 19 Dec 2026: footers moved to Header & Footer Builder (UAE)
- Footers come from HFE templates (wp-admin: UAE > Header & Footer Builder), not from page content: Footer Grey (7890) on all pages except Contact, Teej Package and backup page 9262; Footer White (7884) on all posts; Footer Contact Page (9450) on Contact only. All have "Enable for Elementor Canvas" on.
- New pages and posts need no footer sections of their own. Draft 9425 (NRI page) still has its own footer sections: remove them before publishing.
- Copyright: "Copyright © 2024 - [hfe_current_year] Prenup India. All rights reserved." The static site bakes the year in at build time, so `.github/workflows/yearly-rebuild.yml` runs deploy.yml for prenupindia at 00:05 IST every 1 January.

## Caching plugin replaced by the build (22 Dec 2026)
- `BUILD_ARGS` in `site.env` does what LiteSpeed Cache did here: one merged stylesheet, scripts deferred in order, emoji script removed. LiteSpeed Cache can be off.
- This ends the LiteSpeed critical CSS idea above (QUIC.cloud, reminder 17 Jan 2027). If more phone speed is wanted, critical CSS would go in `mirror.py`.
- The form step (`frozen-forms.json`) now also works on unminified HTML.

## Oracle move (status 22 Dec 2026)
- Phase 1 inventory done. This domain has 7 mailboxes on the shared cPanel account; all forward off-server.
- Still on cPanel: WordPress (until Phase 3) and mail (until Phase 4). Oracle server setup is in `server/oracle/`; VM not yet created (Phase 2).
- Database for this site is not yet mapped; that happens during the Phase 3 restore.

## PageSpeed and LiteSpeed notes (closed)
- **PageSpeed (18 Dec 2026), render-blocking 1,280 ms est.:**
  - `/wp-content/litespeed/css/968112bb….css` (103 KiB, LiteSpeed combined CSS, blocking).
  - `/wp-includes/js/jquery/jquery.min.js` (31.5 KiB, blocking in head).
  - LiteSpeed settings (read-only check): CSS combine, CSS async, UCSS and JS defer are on. `jquery.min.js` and `jquery.js` are in the JS defer exclusions, so jQuery core is not deferred.
  - LiteSpeed critical/unused CSS generation (QUIC.cloud) is out of free monthly quota, so CSS stays blocking.
  - Options: remove jQuery from the defer exclusions and test; apply the CSS async and jQuery defer step in the static build (`mirror.py`) instead of LiteSpeed; or wait for the quota reset or upgrade.

## Earlier wording (replaced on 25 Dec 2026)

```text
Context for people and AI assistants working on this site. Verify before relying on it.
Last updated 22 Dec 2026. Shared setup: `docs/SITES-CONTEXT.md`.
| Public site | https://prenupindia.com (served by Cloudflare Pages project `prenupindia`) |
| Per-site files | `sites/prenupindia/` (redirects, robots, `_routes.json`, `functions/`), `wordpress/prenupindia/` (WPCode snippets) |
| Stack seen on the live HTML (18 Dec 2026) | WordPress 7.2, Elementor 4.4.3, LiteSpeed Cache (combined CSS and JS), Performance Lab plugins |
Note: confirmed 18 Dec 2026 that prenupindia.com is served by Cloudflare Pages (`site.env` `LIVE=true`; `prenupindia.pages.dev` matches the live HTML). `docs/SITES-CONTEXT.md` updated to match.
- Ask before deleting anything. Keep the design unchanged.
- Never handle passwords, tokens or keys.
- **Anchors:** home hero "Create Prenup" button should scroll to `#prenup-scroll` (Prenup Packages section). Other `#` anchors may have broken in the migration; see earlier thread.
- Snippets carry their WPCode title at the top; the owner pastes them into WordPress.
```
