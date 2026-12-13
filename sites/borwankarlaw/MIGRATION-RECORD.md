# borwankarlaw.com → Cloudflare Pages: migration record

Started 13 Dec 2026. Pattern copied from dictummedia.com / ankurborwankar.com (the shared
checklist lives in `docs/SITES-CONTEXT.md`).

## Status: pipeline added — test deploy not run yet

WordPress still serves borwankarlaw.com (addon domain on the cPanel server). There is no
wp.borwankarlaw.com yet, and no Pages project.

## What was added (13 Dec 2026)

- `deploy.yml`: `site=borwankarlaw`. Test-phase defaults written in the YAML (repo variables
  belong to ankurborwankar): source `https://borwankarlaw.com`, root-relative links
  (`TARGET_BASE` blank), `NOINDEX=true`, Pages project `borwankarlaw`, site dir
  `sites/borwankarlaw/`. Go-live values are in the comment in the YAML.
- `check.yml`: `site=borwankarlaw` compares `https://borwankarlaw.com` with
  `https://borwankarlaw.pages.dev` (leak check: `wp.borwankarlaw.com` must never appear in the copy).
- `sites/borwankarlaw/`: `robots.txt` (hand-kept, AI-training opt-outs, Rank Math sitemap URL
  assumed), `redirects.txt` and `extra-urls.txt` as empty templates.
- `wordpress/borwankarlaw/`: WPCode deploy-trigger snippet (`client_payload.site = borwankarlaw`,
  clears Elementor / WP-Optimize / Rank Math caches first, same as dictummedia's) and the
  Web3Forms form snippet for the static copy.

## Caveat: the live host serves a JS challenge to non-browsers

On 13 Dec 2026 `https://borwankarlaw.com/` answered datacenter requests with a JavaScript
interstitial ("One moment, please…", nonce-based CSP, `cf-edge-cache: no-cache` header —
Cloudflare already in front, challenge mode on). The exporter may receive that interstitial
instead of pages; `mirror.py`'s `--min-files` guard will then refuse to deploy a challenge-page
crawl (good, but the export fails). Before the first test export: whitelist the crawler or turn
the challenge down for the crawl, or wait until wp.borwankarlaw.com exists and export from there.

## Open items (shared checklist order)

1. Inventory: pages, forms (plugin + form IDs), active Rank Math redirects → `redirects.txt`,
   schema, scripts; run `dns-report.yml` (borwankarlaw.com is already in its default domain list).
2. Lower DNS TTLs to 300 (wait out the old TTL).
3. Create `wp.borwankarlaw.com` in cPanel pointing at the addon-domain folder; AutoSSL.
4. First test export: `deploy.yml` with `site=borwankarlaw` → check
   `https://borwankarlaw.pages.dev` (console, fonts, forms, chat, schema, Lighthouse); add
   JS-discovered URLs to `sites/borwankarlaw/extra-urls.txt`.
5. Cloudflare: add the zone, import a zone file built from the current nameserver's answers,
   all records DNS only, then `dns-compare.yml` with
   `zone=borwankarlaw.com names_file=sites/borwankarlaw/zone-names.txt` until 0 differences
   (`zone-names.txt` to be built from the dns-report when DNS work starts).
6. Go-live: flip the `deploy.yml` case to `SOURCE_URL=https://wp.borwankarlaw.com`,
   `TARGET_BASE=https://borwankarlaw.com`, `NOINDEX=false`; then DB backup → privileged
   search-replace → `.htaccess` noindex for wp. → live export → nameservers → Pages custom
   domains → www→root redirect → old zone's @ A at Cloudflare IPs (TTL 300) → email test.
   Exclude borwankarlaw.com and www.borwankarlaw.com from AutoSSL once Cloudflare serves them.
7. After: Search Console sitemap, Web Analytics, AI Crawl Control, DMARC Management.

## Assumptions to verify (could not crawl the live site)

- Same plugin stack as the other two sites: Elementor, WP-Optimize, Rank Math, Ninja Forms.
- WordPress address currently `https://borwankarlaw.com`; contact email `contact@borwankarlaw.com`.
- Rank Math sitemap at `/sitemap_index.xml`.
