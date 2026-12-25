# SITE_CONFIG: borwankarlaw.com

Last updated 25 Dec 2026. Shared build setup: `docs/SITES-CONTEXT.md`. History: `HISTORY.md`.

## Setup
| Item | Value |
|---|---|
| Public site | https://borwankarlaw.com (Cloudflare Pages project `borwankarlaw`, static since 15 Dec 2026) |
| Edited in | WordPress + Elementor at wp.borwankarlaw.com (Easy MCP connector "Borwankar Law WordPress") |
| Build | `deploy.yml` site=borwankarlaw (settings in `sites/borwankarlaw/site.env`) |
| Publish | WPCode deploy-trigger snippet (`wordpress/borwankarlaw/trigger-snippet.php`), live ~5 min later |
| Per-site files | `sites/borwankarlaw/` (redirects, robots, extra-urls, zone-names) |

LiteSpeed is no longer used; the build merges stylesheets (`BUILD_ARGS` in `site.env`).
Oracle move: see `docs/HOSTING-NOTES.md`.

## Rules
- `/book` is a real consultation booking page.
- Ignore the "DM Site Footer 20231216" Elementor template.
- Ask before deleting anything. Keep the design unchanged. Never handle passwords, tokens or keys.
- Claude creates and edits snippets through the site's WordPress connector. Show the change and get a go before changing anything live. Each snippet starts with its WPCode title.
- PRs: owner merges. Deploy only main to production.
- WordPress changes are made in WordPress, not by PR. Update an existing snippet before writing a new one. Before re-running a failed deploy, confirm which site it is for.

## Snippets
- 4062 blog banner
- 4063 blog styles
- 4069 blog index
- 4095 "BoLaw Desktop Card Alignment - By Claude"
- 4112 "Faster page loads (replaces Speculative Loading) - By Claude"
- 4141 must stay off.

## Templates
- The desktop and phone menus are HTML widgets in header template 3584. Links are typed in those widgets, so a menu change goes there and in the WordPress menu.
- Home HTML has: hero image preload (mobile + desktop), inline SVG icons, disclaimer popup, `static-export` meta. Home has no forms.

## Known issues
- No Search Console service account yet (`GSC_SERVICE_ACCOUNT_JSON`).
- Keep the ElementsKit Lite Header Footer module off (it caused a double header on the 404 page).
