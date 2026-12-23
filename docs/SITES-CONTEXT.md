# Sites context: WordPress → Cloudflare Pages (static) setup

Context file for people and AI assistants working on Ankur Borwankar's sites.
Last updated 22 Dec 2026. Per-site records: `sites/dictummedia/GO-LIVE.md`,
`sites/ankurborwankar/MIGRATION-RECORD.md`.

## The sites

| Site | Visitors see | Edited in | Status |
|---|---|---|---|
| ankurborwankar.com | Cloudflare Pages project `ankurborwankar` | WordPress at wp.ankurborwankar.com | static since 11 Dec 2026 |
| dictummedia.com | Cloudflare Pages project `dictummedia` | WordPress at wp.dictummedia.com | static since 12 Dec 2026 |
| borwankarlaw.com | Cloudflare Pages project `borwankarlaw` | WordPress at wp.borwankarlaw.com | static since 15 Dec 2026, files in `sites/borwankarlaw/` |
| prenupindia.com | Cloudflare Pages project `prenupindia` (per `sites/prenupindia/site.env`, `LIVE=true`; live HTML served by Cloudflare) | WordPress at wp.prenupindia.com | static (go-live date not recorded) |
| bobokart.com, dictumnews.com | WordPress on the cPanel server | same | not migrated |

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
- Forms: dictummedia uses Ninja Forms markup + the Web3Forms snippet (static copy only, detected via
  `<meta name="static-export">`). Web3Forms blocks scripted browsers from data centres: real sends
  must be tested from a normal browser.
- Zoho SalesIQ only loads on the registered domain (not on *.pages.dev).
- Search, comments and logged-in features don't work on the static sites.

## Working rules (from the owner)

- Never handle passwords, API tokens or keys; the owner pastes them into wp-admin, GitHub
  secrets or wp-config. Public keys (e.g. Web3Forms) are fine.
- Ask before deleting anything. Keep the design unchanged.
- Snippets: the AI writes them (with a WPCode title at the top), the owner pastes them into WPCode.
- Manage WordPress through the Easy MCP connectors (not WPVibe). Run image edits one at a time.
- Be fast: batch changes, one test round at the end, short updates.
- Lessons: clear Elementor + WP-Optimize caches before rebuilds; Elementor `set_fields` can't write
  image/link fields (use set_image with an attachment ID; upload sub-sizes as their own attachments
  for backgrounds); Easy MCP `wp_cli_run` refuses plugin/config/db commands; site cache clear has a
  5-minute cooldown; don't defer scripts with a plugin on Elementor (CLS); the build's `--defer-js`
  keeps the order and showed no layout shift (22 Dec 2026).

## Moving a site: checklist that worked

1. Inventory: pages, forms, redirects, schema, scripts, DNS (who hosts it: Hostinger or ns3/ns4.777servers.com).
2. Lower TTLs to 300 (wait out the old TTL, usually 4 h).
3. Create `wp.<domain>` in cPanel pointing at the same folder; AutoSSL.
4. Replace forms; add the site to the pipeline; check the pages.dev copy (console, fonts, forms, chat, schema, Lighthouse).
5. Cloudflare: add the zone, **import a zone file built from the current nameserver's answers**,
   set every record to DNS only, run `dns-compare.yml` against the Cloudflare nameserver until 0 differences.
6. Go-live: DB backup → privileged search-replace `https://<domain>` → `https://wp.<domain>`
   (plain and JSON-escaped; `https://` keeps email addresses intact) → `.htaccess` noindex for wp.
   → live export → change nameservers → once the zone is active add Pages custom domains
   (Cloudflare replaces @ and www) → www→root Redirect Rule → point the old zone's @ A at
   Cloudflare's IPs (TTL 300) → test email both ways.
7. After: Search Console sitemap, Web Analytics, AI Crawl Control, DMARC Management; remove
   plugins that only matter when WordPress serves visitors.

## AutoSSL on the cPanel server (why it keeps failing)

AutoSSL proves control of every name it puts on a certificate, either over HTTP
(`/.well-known/...` on the server) or by writing a DNS TXT record into the zone **on the server**.
Once a domain's DNS moves to Cloudflare, both fail for the names Cloudflare serves: HTTP checks
reach Cloudflare/Pages instead of the server, and the TXT record lands in the old zone nobody asks.
Failing names make AutoSSL issue a smaller certificate or hold off replacing the existing one
(it avoids swapping in a certificate that covers fewer names), so renewals stall until someone
runs it by hand. Fix: in cPanel → SSL/TLS Status, **exclude from AutoSSL every name Cloudflare
serves** (e.g. dictummedia.com, www.dictummedia.com, ankurborwankar.com, www.ankurborwankar.com);
Cloudflare provides those certificates. Keep the names that still point at the server
(mail., wp., cpanel., webmail., addon domains). Confirm against the AutoSSL log
(SSL/TLS Status → View log) for the exact failing names.

## Oracle move: status

Goal: move WordPress and domain mail off the paid cPanel host onto Oracle Cloud Always Free and Cloudflare Email Routing. Gmail POP fetching ends in January 2027, so mail must move before then.

| Phase | What | Status |
|---|---|---|
| 1 | Inventory (read-only cPanel UAPI workflow `cpanel-inventory.yml`, encrypted report) | Done 22 Dec 2026 |
| 2 | Oracle VM and server setup (`server/oracle/`, workflow `oracle-server.yml`) | Scripts ready; waiting for the VM and first run |
| 3 | WordPress restore and wp. switch | Not started |
| 4 | Mail switch | Not started; must finish before January 2027 |
| 5 | bobokart.com and dictumnews.com as static pages | Not started |
| 6 | Watch, cPanel cancel checklist | Not started |

Inventory counts (22 Dec 2026, counts only): 5 hosted domains (1 main, 4 addon) and 4 wp. subdomains; 24 mailboxes, all forwarding off-server, none without a forwarder; 6 databases; 5 cron jobs.

