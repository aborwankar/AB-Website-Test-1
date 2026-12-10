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
