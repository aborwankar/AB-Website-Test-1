# ankurborwankar.com → Cloudflare Pages (automatic static export)

WordPress stays your editor (Elementor and all). On publish, WordPress asks
GitHub to run `scripts/mirror.py`, which copies the site as static files and
deploys them to Cloudflare Pages.

```
WordPress (edit) ──publish──> GitHub Actions (export) ──deploy──> Cloudflare Pages (visitors)
```

## Phase 1 — test deploy (live domain untouched)

1. **Create a GitHub repository** (private is fine), e.g. `ankurborwankar-static`.
2. **Upload these files** keeping the folders: `.github/workflows/deploy.yml`,
   `scripts/mirror.py`, `scripts/extra-urls.txt`, `wordpress/trigger-snippet.php`.
   The `.github` folder is hidden on some computers — if GitHub's upload page
   skips it, create the file there with *Add file → Create new file* and paste
   `deploy.yml`'s contents, naming it `.github/workflows/deploy.yml`.
3. **Cloudflare API token:** Cloudflare dashboard → My Profile → API Tokens →
   Create Token → Custom token → Permissions: *Account · Cloudflare Pages · Edit*
   → Create. Copy it.
   **Account ID:** Cloudflare dashboard → Workers & Pages → shown on the right.
4. **GitHub secrets:** repo → Settings → Secrets and variables → Actions →
   New repository secret: `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`.
5. **Run it:** repo → Actions → *Export WordPress to Cloudflare Pages* → Run workflow.
6. **Check** `https://ankurborwankar.pages.dev` against the live site. The run's
   *export-report* download lists any URLs that failed. Anything that only
   JavaScript loads can be added to `scripts/extra-urls.txt`.

Test deploys send `X-Robots-Tag: noindex`, so search engines ignore the copy.

## Phase 2 — publish automatically from WordPress

1. GitHub → Settings → Developer settings → Fine-grained tokens → Generate:
   only this repository, permission *Contents: Read and write* (GitHub requires
   this for "repository dispatch" triggers).
2. Add to `wp-config.php`:
   ```php
   define( 'AB_STATIC_GH_REPO',  'YOUR-USERNAME/ankurborwankar-static' );
   define( 'AB_STATIC_GH_TOKEN', 'github_pat_...' );
   ```
3. Add `wordpress/trigger-snippet.php` as a PHP snippet in WPCode and enable it.
   Publishing/updating a page, post, gallery or menu now redeploys within ~2 min
   plus the export time. Anything else: use *Run workflow* by hand.

## Phase 3 — switch the domain (later, planned separately)

WordPress moves to a private address (e.g. `wp.ankurborwankar.com`), then set
repository **variables**: `SOURCE_URL=https://wp.ankurborwankar.com`,
`TARGET_BASE=https://ankurborwankar.com`, `NOINDEX=false`, and attach
`ankurborwankar.com` as a custom domain on the Pages project.

## Known limits

- The contact form (Ninja Forms) can't submit on a static site — needs a replacement.
- Search, comments and logged-in features don't work.
- Free plan: 20,000 files per site, 25 MiB per file, 500 builds a month.

## Second site: dictummedia.com

Same pipeline, chosen with the `site` input (`ankurborwankar` is the default, so
existing triggers are unchanged). dictummedia's settings are written in the
workflows themselves (repo variables belong to ankurborwankar):

- `deploy.yml` — `site=dictummedia`: Pages project `dictummedia`, redirects and
  robots from `sites/dictummedia/`. Optional `source` / `target` / `noindex`
  overrides (`target=relative` = root-relative links). WordPress triggers it with
  `client_payload.site = dictummedia` (`wordpress/dictummedia/trigger-snippet.php`).
- `check.yml` — `site=dictummedia` compares the live site with dictummedia.pages.dev
  and tests the contact form (mocked; `real_submit=yes` sends one real entry).
- `dns-report.yml` — read-only DNS/HTTP/TLS report pushed to the `reports` branch.
- Forms: `wordpress/dictummedia/web3forms-snippet.html` sends Ninja Forms entries
  to Web3Forms on the static copy only.

Dispatch from the command line (GraphQL is blocked, so use REST):
`gh api -X POST repos/aborwankar/AB-Website-Test-1/actions/workflows/deploy.yml/dispatches -f ref=main -f 'inputs[site]=dictummedia'`

## Third site: borwankarlaw.com

Same pipeline, chosen with the `site` input (`borwankarlaw`). Status: pipeline
added, test deploy not run yet — WordPress still serves borwankarlaw.com and
`wp.borwankarlaw.com` does not exist yet (full record:
`sites/borwankarlaw/MIGRATION-RECORD.md`).

- `deploy.yml` — `site=borwankarlaw`: test-phase defaults in the YAML — source
  `https://borwankarlaw.com`, root-relative links, `noindex=true`, Pages project
  `borwankarlaw`, redirects and robots from `sites/borwankarlaw/`. At go-live
  change the case to `SOURCE_URL="https://wp.borwankarlaw.com"`,
  `TARGET_BASE="https://borwankarlaw.com"`, `NOINDEX="false"` (comment marks the spot).
- `check.yml` — `site=borwankarlaw` compares the live site with
  `borwankarlaw.pages.dev` (leak check: `wp.borwankarlaw.com`).
- **Challenge warning:** borwankarlaw.com currently answers non-browser requests
  with a JavaScript interstitial ("One moment, please…"; Cloudflare is already in
  front, `cf-edge-cache` header). The crawler may get that page instead of the
  site; `mirror.py`'s `--min-files` guard then refuses to deploy a challenge-page
  crawl. Whitelist the crawler or export from `wp.borwankarlaw.com` once it exists.
- Forms: `wordpress/borwankarlaw/web3forms-snippet.html` sends Ninja Forms entries
  to Web3Forms on the static copy only — paste a Web3Forms access key (create it
  for contact@borwankarlaw.com) and fill in the Ninja Forms form IDs in `FORMS`.
- Trigger: `wordpress/borwankarlaw/trigger-snippet.php` in WPCode dispatches
  `client_payload.site = borwankarlaw` (same `AB_STATIC_GH_REPO` /
  `AB_STATIC_GH_TOKEN` wp-config constants as the other sites).

Dispatch from the command line (test phase):
`gh api -X POST repos/aborwankar/AB-Website-Test-1/actions/workflows/deploy.yml/dispatches -f ref=main -f 'inputs[site]=borwankarlaw'`
