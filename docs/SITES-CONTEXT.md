# Sites context: WordPress → Cloudflare Pages (static) setup

Context file for people and AI assistants working on Ankur Borwankar's sites.
Last updated 25 Dec 2026. Per-site records: `sites/dictummedia/GO-LIVE.md`,
`sites/ankurborwankar/MIGRATION-RECORD.md`.

## The sites

| Site | Visitors see | Edited in | Status |
|---|---|---|---|
| ankurborwankar.com | Cloudflare Pages project `ankurborwankar` | WordPress at wp.ankurborwankar.com | static since 11 Dec 2026 |
| dictummedia.com | Cloudflare Pages project `dictummedia` | WordPress at wp.dictummedia.com | static since 12 Dec 2026 |
| borwankarlaw.com | Cloudflare Pages project `borwankarlaw` | WordPress at wp.borwankarlaw.com | static since 15 Dec 2026, files in `sites/borwankarlaw/` |
| prenupindia.com | Cloudflare Pages project `prenupindia` (per `sites/prenupindia/site.env`, `LIVE=true`; live HTML served by Cloudflare) | WordPress at wp.prenupindia.com | static (go-live date not recorded) |
| bobokart.com | WordPress on the cPanel server | same | not migrated |
| dictumnews.com, indusdictum.com | static, Cloudflare Pages | wp. address | live since 31 Dec 2026, see each SITE_CONFIG.md |

All WordPress installs live on one shared cPanel account (Apache, server 103.14.121.95,
reverse DNS `ns3-777m.333servers.com`). **dictummedia.com is the account's main domain**;
the others are addon domains in folders inside `public_html`. cPanel: **https://mail.dictummedia.com:2083**.
Registrar for all: Hostinger. Mail for every domain stays on the cPanel server.

## How publishing works

1. Edit in Elementor on the wp. address. Changes are visible there immediately
   (wp. is `noindex` via `.htaccess` `X-Robots-Tag`, scoped to that host only).
2. Publishing/updating (pages, Elementor templates, menus, WPCode snippets, Customizer) makes the
   WPCode deploy-trigger snippet send a `repository_dispatch` to GitHub
   `aborwankar/AB-Website-Test-1` two minutes later (dictummedia's also clears the Elementor and
   WP-Optimize caches first). `client_payload.site` picks the site; none = ankurborwankar.
3. `deploy.yml` runs `scripts/mirror.py`: crawls the wp. site, rewrites links to the public
   domain, adds plugin on-demand JS from WordPress.org, writes `_redirects`, `_headers`, robots.txt,
   and deploys with wrangler. Live about 5 minutes after publishing.
4. Manual run (GraphQL is blocked for the AI sandbox; use REST):
   `gh api -X POST repos/aborwankar/AB-Website-Test-1/actions/workflows/deploy.yml/dispatches -f ref=main -f 'inputs[site]=dictummedia'`

5. Try a change first: run `deploy.yml` from the change's branch with `preview=yes`. It publishes to
   `https://preview.<project>.pages.dev` (noindex) and leaves the live site alone. Then run `check.yml` with
   `all_pages=yes`, `live=https://<domain>` and `copy=` that address to compare every page. Leave a few minutes
   between builds: after about six in ten minutes the server's firewall answers with a "One moment, please" page
   (the build then stops and the live site stays as it is).

## Repo map

- `scripts/mirror.py` – exporter. Options: `--site-dir`, `--replace OLD=NEW`, `--min-files`,
  `--merge-css` (merges each run of neighbouring `<link rel=stylesheet>` tags in `<head>` into one hashed
  file in `/assets-css/`, same order so the design is unchanged), `--merge-inline-css` (inline styles too), `--defer-js`,
  `--drop-emoji`, `--page-query`. Pictures listed in `sites/<site>/images.txt` are saved again as smaller files. Each site's choice is `BUILD_ARGS` in `sites/<site>/site.env` (ankurborwankar's is in
  `deploy.yml`). This replaces the caching plugins (LiteSpeed Cache, WP-Optimize): turn a part off by removing its option.
  (refuses to deploy a crawl smaller than 100 files, e.g. a firewall challenge page).
  `scripts/require_styles.py` then refuses an export whose pages link to styles it doesn't hold (WordPress
  clears Elementor's styles on every save, also while an export runs). The current site stays; run it again.
- `scripts/` – ankurborwankar's redirects.txt / robots.txt / extra-urls.txt; `sites/dictummedia/` – dictummedia's.
- Workflows: `deploy.yml` (export+deploy, `site` input; dictummedia defaults written in the YAML
  because repo variables belong to ankurborwankar), `check.yml` (Playwright compare live vs copy,
  screenshots to the `screens` branch, form test), `lighthouse.yml`, `image-audit.yml`,
  `dns-report.yml` / `dns-compare.yml` / `dns-zonefile.yml` (read-only DNS tools, output to the
  `reports` branch).
- Redirects: the only live 301s are the site's `redirects.txt` (`sites/<site>/`, or `scripts/` for
  ankurborwankar), which `mirror.py` writes to Pages' `_redirects` (2,000 static / 100 dynamic limit).
  Rank Math redirects on wp. are not in the public path. Add each source with and without the
  trailing slash. After a deploy run `check-redirects.yml` (`site` input) to confirm every rule.
- `wordpress/` – WPCode snippets (each starts with its WPCode title).
- `migrate.yml` + `scripts/migrate/` – scripted migration steps (scaffold, Cloudflare zone, go-live);
  follow `docs/MIGRATION-CHECKLIST.md`. Newer sites keep their deploy settings in `sites/<site>/site.env`.

## Static-site specifics

- `_headers`: 30-day cache for uploads/plugins/themes/wp-includes; `elementor/css` no-cache;
  `Access-Control-Allow-Origin *` on fonts (so the wp. editor shows the right fonts); `/assets-css/*`
  (merged CSS, named by content hash) is cached for a year, immutable.
- Forms: dictummedia's Ninja Forms is switched off; snippet 6199 replaces its contact and Ukraine
  forms. The static copy is detected via `<meta name="static-export">`. Web3Forms blocks scripted browsers from data centres: real sends
  must be tested from a normal browser.
- Zoho SalesIQ only loads on the registered domain (not on *.pages.dev).
- Search, comments and logged-in features don't work on the static sites.

## Working rules (from the owner)

- Never handle passwords, API tokens or keys; the owner pastes them into wp-admin, GitHub
  secrets or wp-config. Public keys (e.g. Web3Forms) are fine.
- Ask before deleting anything. Keep the design unchanged.
- Snippets: the AI creates and edits them through the WordPress connector (WPCode title at the top).
- Manage WordPress through the Easy MCP connectors (not WPVibe). Run image edits one at a time.
- Be fast: batch changes, one test round at the end, short updates.
- Lessons: clear Elementor caches before rebuilds; Elementor `set_fields` can't write
  image/link fields (use set_image with an attachment ID; upload sub-sizes as their own attachments
  for backgrounds); Easy MCP `wp_cli_run` refuses plugin/config/db commands; site cache clear has a
  5-minute cooldown; don't defer scripts with a plugin on Elementor (CLS); the build's `--defer-js`
  keeps the order and showed no layout shift (22 Dec 2026).

Moving a site, AutoSSL and the Oracle move: see `docs/HOSTING-NOTES.md`.

## Quick rebuilds (dictumnews, indusdictum)

`INCREMENTAL=true` in `site.env`: a build reads again only new, edited and removed articles, the archives
that list them, and home, pages, feeds and sitemaps. It reads everything when the design, menus or builder
changed, after 7 days, on the last retry, or with `full=yes`. A deploy-trigger snippet for these sites must send
`client_payload.full=yes` for saves that are not articles (reusable blocks, settings): an edit to a shared
block does not change any article's date. "More to read" lists on untouched articles refresh at the next full read.

