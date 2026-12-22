# SITE_CONFIG: ankurborwankar.com

Context for people and AI assistants working on this site. Verify before relying on it.
Last updated 22 Dec 2026. Shared setup: `docs/SITES-CONTEXT.md`. History: `sites/ankurborwankar/MIGRATION-RECORD.md`.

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

## Footer (since 19 Dec 2026)
- Footers come from HFE templates (wp-admin: UAE > Header & Footer Builder), not from page content. "Footer 1" (ID 25609) is on Entire Website except Contact; "Footer 1 - Contact Only" (ID 37450) is on Contact only. Both have "Enable for Elementor Canvas" on. Pages use the Full Width template and the footer still renders.
- Footer 1 = black "Connect With Ankur" strip + Footer Main (#FCF8FC) + bottom bar. The Contact-only copy has no strip because Contact keeps its own "Connect With Ankur" strip mid-page, above "Spoken At".
- Copyright: "Copyright © 2017 - [hfe_current_year] Ankur Borwankar. All rights reserved." (shown with an en dash). The static site bakes the year in at build time, so `.github/workflows/yearly-rebuild.yml` runs deploy.yml for ankurborwankar at 00:15 UTC on 1 January (PR #45).
- New pages and posts need no footer sections of their own.
- Photos and Articles lost the small arrow notch that sat above their strip (owner chose to drop it, 19 Dec 2026). Elementor revisions of every stripped page are kept.
- Test drafts "TEST footer - Home/Contact/Author" (37438, 37439, 37440) were made for previews; trash only with the owner's yes.

## Decisions and history
- 18 Dec 2026: deleted Performance Lab, Classic Editor, Image Placeholders and WP-Optimize; deactivated View Transitions (replaced by WPCode CSS snippet "View transitions (native CSS, replaces View Transitions plugin) - By Claude", copy `wordpress/ankurborwankar/view-transitions-snippet.css`). Speculative Loading kept. Modern Image Formats and Enhanced Responsive Images left active.
- Cloudflare: Early Hints on since 18 Dec; Speed Brain, Rocket Loader and minify off. Zaraz/GA4 notes live in project memory and `zaraz-ga4/`.
- Hero preload snippet: `wordpress/ankurborwankar/hero-preload-snippet.php` (WPCode "Hero image preload at top of head (front page) - By Claude").

## Oracle move (status 22 Dec 2026)
- Phase 1 inventory done. This domain has 2 mailboxes on the shared cPanel account; all forward off-server.
- Still on cPanel: WordPress (until Phase 3) and mail (until Phase 4). Oracle server setup is in `server/oracle/`; VM not yet created (Phase 2).
- Database for this site is not yet mapped; that happens during the Phase 3 restore.
