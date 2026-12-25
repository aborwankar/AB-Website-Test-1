# SITE_CONFIG: dictummedia.com

Last updated 25 Dec 2026. Shared build setup: `docs/SITES-CONTEXT.md`. History: `HISTORY.md`, `GO-LIVE.md`.

## Setup
Active. Static copy on Cloudflare Pages; WordPress is the editor only. Owner: Ankur Borwankar.

| Layer | Value |
|---|---|
| Public site | https://dictummedia.com (Pages project `dictummedia`, also `dictummedia.pages.dev`) |
| www | Pages custom domain + Cloudflare Redirect Rule "Redirect from WWW to root" (301) |
| Editor | https://wp.dictummedia.com (Astra + Elementor, `noindex` via `.htaccess` for that host only) |
| Host | Shared cPanel server 103.14.121.95 (`https://mail.dictummedia.com:2083`); email stays here |
| DNS / CDN | Cloudflare zone `35a0aa063dc059df15c50a7bc44df126`, nameservers gemma/lee.ns.cloudflare.com, registrar Hostinger |
| Deploy | Publish on wp. -> WPCode snippet 5878 (2 min delay) -> `deploy.yml` (`site=dictummedia`) -> `scripts/mirror.py` -> wrangler (about 5 min) |
| Manual deploy | `gh api -X POST repos/aborwankar/AB-Website-Test-1/actions/workflows/deploy.yml/dispatches -f ref=main -f 'inputs[site]=dictummedia'` |
| Files | `sites/dictummedia/` (redirects, robots, extra-urls, zone-names), `/wordpress/dictummedia/` |

Plugins that matter: Elementor, Essential Addons, UAE header/footer, Rank Math, WPCode Lite, UpdraftPlus, Easy MCP AI.
The build defers scripts and removes the emoji script (`BUILD_ARGS` in `site.env`). WP-Optimize is off.
The live 301s are `redirects.txt`; Rank Math redirects on wp. do not reach visitors.
Oracle move: see `docs/HOSTING-NOTES.md`.

## Rules
- Never handle passwords, tokens or keys. Ask before deleting. Keep the design unchanged.
- Claude creates and edits snippets through the site's WordPress connector. Show the change and get a go before changing anything live. Each snippet starts with its WPCode title.
- Clear Elementor caches before a rebuild. Use Elementor Shortcode widgets for forms, never the WordPress-widget wrapper.
- Contact form only on /contact/ and the Ukraine page. Never name competitors on the site.
- Ninja Forms is switched off. Keep its old entries.
- Rank Math Redirections fallback must stay **Default 404**.
- WordPress changes are made in WordPress, not by PR. Update an existing snippet before writing a new one. Before re-running a failed deploy, confirm which site it is for.

## Snippets
Must stay on:
- 5877 "Web3forms - By Claude": checks and sends the contact and Ukraine forms on the public site. 6199 only draws them.
- 6114 "Faster page loads (replaces Speculative Loading) - By Claude"
- 6115 "DM Enquiries Page (replaces Ninja Forms submissions) - By Claude"
- 6186 "DM Enquiries Copy (live forms to WordPress) - By Claude"
- 6199 "DM Contact and Ukraine Forms (replaces Ninja Forms) - By Claude"

Others: 5878 deploy trigger, 5876 GA4 (inactive), 5807/5742/5741/5739/5738 performance, 5736 Zoho SalesIQ.
Never publish drafts 6189 or 6190.

## Templates
- Footer: HFE template "Footer 1" (1319), Display On Entire Website, Canvas on. Pages carry no footer sections; new pages need none.
- Header: HFE "Old Header - Copy" (5497), Entire Website.
- Copyright year is `[hfe_current_year]`; `yearly-rebuild.yml` rebuilds on 1 Jan.

## Known issues
- A dictummedia export with no `site/404.html` fails in `deploy.yml`. Without that file Pages serves the homepage with 200 for unknown URLs.
