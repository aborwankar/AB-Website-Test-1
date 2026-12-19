# SITE_CONFIG: ankurborwankar.com

Context for people and AI assistants working on this site. Verify before relying on it.
Last updated 19 Dec 2026. Shared setup: `docs/SITES-CONTEXT.md`. History: `sites/ankurborwankar/MIGRATION-RECORD.md`.

## Setup
| Item | Value |
|---|---|
| Public site | https://ankurborwankar.com (Cloudflare Pages project `ankurborwankar`, www -> root), static since 11 Dec 2026 |
| Edited in | WordPress + Elementor at wp.ankurborwankar.com (noindex) |
| Build | `deploy.yml` runs `scripts/mirror.py` with `--merge-css`; ankurborwankar is the default `site` (repo variables `SOURCE_URL`, `TARGET_BASE`, `NOINDEX`) |
| Publish trigger | WPCode PHP snippet "Static site deploy trigger - By Claude" (ID 37350, source `wordpress/trigger-snippet.php`). It dispatches `site=ankurborwankar` two minutes after a public publish or update, and also on `elementor-hf` (header/footer) and Elementor template saves. While it is inactive nothing deploys automatically. |
| Per-site files | `scripts/` (redirects.txt, robots.txt, extra-urls.txt), `wordpress/ankurborwankar/` (WPCode snippets) |
| Stack | WordPress, Elementor 4.4.3, Kadence theme, UAE/HFE (Header & Footer Builder), Essential Addons, FooGallery, Rank Math, WPCode |
| Forms | Contact page only: a form in the page body (Web3Forms handler on the static copy, detected via `<meta name="static-export">`). No forms in footers. |

## Rules
- Ask before deleting anything. Keep the design unchanged. Never handle passwords, tokens or keys.
- Snippets carry their WPCode title at the top. Always give a snippet's name when mentioning it.
- Never trash anything created before 19 Dec 2026; trash only test drafts made in the footer work, after the owner's yes.
- Deploy only branch `main`. PRs are for the owner to merge.

## Pages and templates
- 9 published pages (Home 25162, About 25491, Author 25196, Keynote 25188, Entrepreneur 25192, Articles 25528, News 25592, Photos 28200, Contact 25148), all template `elementor_header_footer` (Full Width, not Canvas).
- 12 posts (non-Elementor) under /featured-articles/. The /featured-articles/ archive shadows page 25528.
- 404 page has no footer today.

## Footer (as of 19 Dec 2026)
- Before the work: the 9 pages each hardcode 3 sections (black "Connect With Ankur" strip, "Footer Main" bg #FCF8FC, bottom bar). Posts and the archive use HFE template "Footer 1" (ID 25609), which was a stale 2020 version.
- Contact's "Connect With Ankur" strip (0a9e477) sits mid-page, above "Spoken At".
- Footer 1 (25609) was rebuilt on 19 Dec 2026 to the 2026 footer (Connect strip + Main + bottom bar). Copyright: "Copyright © 2017 - [hfe_current_year] Ankur Borwankar. All rights reserved." The static site bakes the year in at build time, so a yearly rebuild is needed (see below).
- Page footers are removed only after the owner approves previews and sets Display On in UAE > Header & Footer Builder. The connector cannot read or change UAE Display On / Canvas settings.
- Status of the rollout is tracked in the project thread "Plan footer consolidation into HFE templates"; update this section when it finishes.

## Decisions and history
- 18 Dec 2026: deleted Performance Lab, Classic Editor, Image Placeholders and WP-Optimize; deactivated View Transitions (replaced by WPCode CSS snippet "View transitions (native CSS, replaces View Transitions plugin) - By Claude", copy `wordpress/ankurborwankar/view-transitions-snippet.css`). Speculative Loading kept. Modern Image Formats and Enhanced Responsive Images left active.
- Cloudflare: Early Hints on since 18 Dec; Speed Brain, Rocket Loader and minify off. Zaraz/GA4 notes live in project memory and `zaraz-ga4/`.
- Hero preload snippet: `wordpress/ankurborwankar/hero-preload-snippet.php` (WPCode "Hero image preload at top of head (front page) - By Claude").
