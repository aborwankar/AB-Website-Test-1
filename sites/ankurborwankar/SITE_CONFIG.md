# SITE_CONFIG: ankurborwankar.com

Last updated 25 Dec 2026. Shared build setup: `docs/SITES-CONTEXT.md`. History: `HISTORY.md`, `MIGRATION-RECORD.md`.

## Setup
| Item | Value |
|---|---|
| Public site | https://ankurborwankar.com (Cloudflare Pages project `ankurborwankar`, www -> root), static since 11 Dec 2026 |
| Edited in | WordPress + Elementor at wp.ankurborwankar.com (noindex) |
| Build | `deploy.yml` runs `scripts/mirror.py` with `--merge-css`; ankurborwankar is the default `site` (repo variables `SOURCE_URL`, `TARGET_BASE`, `NOINDEX`) |
| Per-site files | `scripts/` (redirects.txt, robots.txt, extra-urls.txt), `wordpress/ankurborwankar/` (WPCode snippets) |
| Stack | WordPress, Elementor 4.4.3, Kadence theme, UAE/HFE (Header & Footer Builder), Essential Addons, FooGallery, Rank Math, WPCode |
| Cloudflare | Early Hints on; Speed Brain, Rocket Loader and minify off. Zaraz/GA4 notes: project memory and `zaraz-ga4/` |

Forms: Contact page only, a form in the page body (Web3Forms handler on the static copy, detected via `<meta name="static-export">`). No forms in footers.
Oracle move: see `docs/HOSTING-NOTES.md`.

## Rules
- Ask before deleting anything. Keep the design unchanged. Never handle passwords, tokens or keys.
- Claude creates and edits snippets through the site's WordPress connector. Show the change and get a go before changing anything live. Each snippet starts with its WPCode title.
- Always give a snippet's name when mentioning it.
- Never trash anything created before 19 Dec 2026; trash only test drafts made in the footer work, after the owner's yes.
- Deploy only branch `main`. PRs are for the owner to merge.
- WordPress changes are made in WordPress, not by PR. Update an existing snippet before writing a new one. Before re-running a failed deploy, confirm which site it is for.

## Snippets
- 37467 "Faster page loads (replaces Speculative Loading) - By Claude" (must stay on)
- 37350 "Static site deploy trigger - By Claude" (source `wordpress/trigger-snippet.php`). Dispatches `site=ankurborwankar` two minutes after a public publish or update, and on `elementor-hf` and Elementor template saves. While inactive nothing deploys automatically.
- "View transitions (native CSS, replaces View Transitions plugin) - By Claude" (copy `wordpress/ankurborwankar/view-transitions-snippet.css`)
- "Hero image preload at top of head (front page) - By Claude" (`wordpress/ankurborwankar/hero-preload-snippet.php`)

## Templates
- 9 published pages (Home 25162, About 25491, Author 25196, Keynote 25188, Entrepreneur 25192, Articles 25528, News 25592, Photos 28200, Contact 25148), all template `elementor_header_footer` (Full Width, not Canvas).
- 12 posts (non-Elementor) under /featured-articles/.
- Footers are HFE templates (UAE > Header & Footer Builder), both with "Enable for Elementor Canvas" on: "Footer 1" (25609) on Entire Website except Contact; "Footer 1 - Contact Only" (37450) on Contact only.
- Footer 1 = black "Connect With Ankur" strip + Footer Main (#FCF8FC) + bottom bar. The Contact copy has no strip because Contact keeps its own mid-page, above "Spoken At".
- New pages and posts need no footer sections of their own.
- Copyright: "Copyright © 2017 - [hfe_current_year] Ankur Borwankar. All rights reserved." (en dash). `yearly-rebuild.yml` redeploys on 1 January from 05:53 IST, with retries until 3 January.

## Known issues
- The /featured-articles/ archive shadows page 25528.
- 404 page has no footer today.
- Test drafts "TEST footer - Home/Contact/Author" (37438, 37439, 37440): trash only with the owner's yes.
