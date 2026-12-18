# SITE_CONFIG: dictummedia.com

Read this first when working on dictummedia.com. Longer history: `GO-LIVE.md`. Repo-wide rules: `/CLAUDE.md`, `/docs/SITES-CONTEXT.md`.
Last updated 18 Dec 2026.

## Status
Active. Static copy on Cloudflare Pages; WordPress is the editor only. Owner: Ankur Borwankar.

## Architecture
| Layer | Value |
|---|---|
| Public site | https://dictummedia.com (Pages project `dictummedia`, also `dictummedia.pages.dev`) |
| www | Pages custom domain + Cloudflare Redirect Rule "Redirect from WWW to root" (301) |
| Editor | https://wp.dictummedia.com (WordPress, Astra + Elementor, `noindex` via `.htaccess` for that host only) |
| Host | Shared cPanel server 103.14.121.95 (`https://mail.dictummedia.com:2083`); email stays here |
| DNS / CDN | Cloudflare zone `35a0aa063dc059df15c50a7bc44df126`, nameservers gemma/lee.ns.cloudflare.com, registrar Hostinger |
| Deploy | Publish on wp. -> WPCode snippet 5878 (2 min delay) -> `repository_dispatch` (`site=dictummedia`) -> `deploy.yml` -> `scripts/mirror.py` crawls wp. -> wrangler deploy (about 5 min) |
| Manual deploy | `gh api -X POST repos/aborwankar/AB-Website-Test-1/actions/workflows/deploy.yml/dispatches -f ref=main -f 'inputs[site]=dictummedia'` |

## Cloudflare (read 18 Dec 2026)
- Worker routes on the zone: none. Page Rules: none. Only zone rule: the www -> root redirect.
- Only Worker on the account: `mailtrack-worker` (not bound to this zone).
- Pages project `dictummedia` has no build config; deploys come from GitHub Actions.

## WordPress
- Plugins that matter: Elementor, Essential Addons, UAE header/footer, Ninja Forms, Rank Math, WPCode Lite, WP-Optimize, UpdraftPlus, Easy MCP AI.
- WPCode snippets: 5878 deploy trigger, 5877 Web3Forms, 5876 GA4 (inactive), 5807/5742/5741/5739/5738 performance, 5736 Zoho SalesIQ.
- Rank Math redirects on wp. do not reach visitors; the live 301s are `redirects.txt` (written to Pages `_redirects`).
- Rank Math 404 fallback is set to **homepage** (see Known issues).

## Files in this folder
`redirects.txt`, `robots.txt`, `extra-urls.txt`, `zone-names.txt`, `GO-LIVE.md`. WPCode snippets: `/wordpress/dictummedia/`.

## Rules
- Never handle passwords, tokens or keys. Ask before deleting. Keep the design unchanged.
- Snippets start with their WPCode title; the owner pastes them.
- Clear Elementor and WP-Optimize caches before a rebuild. Use Elementor Shortcode widgets for forms, never the WordPress-widget wrapper.

## Known issues
### Unknown URLs return 200 with the homepage instead of 404 (found 18 Dec 2026)
- `dictummedia.com/wp-`, `/anything`, `/xmlrpc.php` all answer **HTTP 200 with the homepage HTML** (not a redirect). Same on `dictummedia.pages.dev`.
- Cause: Rank Math Redirections "Fallback behavior" = Redirect to homepage (`redirections_fallback: homepage`). On wp., unknown URLs return 301 to the homepage (confirmed), so `mirror.py` `write_404()` follows the redirect, sees 200, and writes no `404.html`. Pages without a top-level `404.html` behaves like an SPA and serves `/index.html` with 200 for every unknown path.
- Fix (not applied yet): set Rank Math > Redirections > Settings > Fallback Behavior to **Default 404**, clear caches, run a deploy, then check `/404.html` exists and `/wp-` returns 404. Optional safeguard: make `write_404()` fail the run when it gets no 404.
