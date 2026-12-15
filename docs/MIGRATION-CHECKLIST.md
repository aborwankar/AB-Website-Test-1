# Moving the next site: checklist

The scripted way to move a WordPress site on the cPanel server to Cloudflare Pages, built from
the borwankarlaw.com move (15 Dec 2026). Background and lessons: `docs/SITES-CONTEXT.md`.

**Who does what:** **You** = steps that need your sign-in (about 10 minutes in all).
**Claude** = Claude Code with this repo and the site's WordPress (Easy MCP) connector.
**Workflow** = `.github/workflows/migrate.yml` (Actions → "Migrate a site to Cloudflare"),
inputs `site` (short name, e.g. `prenupindia`), `domain`, `phase`, and `confirm` (the domain again,
for `cpanel-prep`, `zone` and `golive`).

**No SSH or WP-CLI on the server:** the host doesn't allow SSH and won't turn it on. Server work
goes through the cPanel API (workflow), the WordPress connector, or a hand step below.

## One-time setup (you)

Create a Cloudflare API token (My Profile → API Tokens → Create Custom Token) and save it as the
repo secret **`CLOUDFLARE_MIGRATE_TOKEN`** (Settings → Secrets and variables → Actions).
The existing `CLOUDFLARE_ACCOUNT_ID` secret is reused.

| Type | Permission | Access | Used for |
|---|---|---|---|
| Zone | Zone | Edit | create the zone |
| Zone | DNS | Edit | import records, Pages CNAMEs, SRV repoint |
| Zone | Single Redirect | Edit | www → root 301 rule |
| Account | Cloudflare Pages | Edit | add custom domains to the Pages project |

Account Resources: your account. Zone Resources: **All zones from an account** → your account
(a zone that doesn't exist yet can't be picked by name). The deploy token stays as it is.

**cPanel:** cPanel → Security → Manage API Tokens → Create (name it e.g. `github-migrate`; an expiry
date is fine). Save three repo secrets:

| Secret | Value |
|---|---|
| `CPANEL_API_TOKEN` | the token cPanel shows once |
| `CPANEL_USER` | your cPanel username (top right in cPanel) |
| `CPANEL_URL` | `https://mail.dictummedia.com:2083` |

A cPanel token can do everything your cPanel login can (all sites and mail on the account), so set
an expiry or delete it after each migration. `phase=status` shows whether GitHub can reach cPanel
on port 2083; if it can't, the cPanel steps fall back to doing them by hand.

**Deploy-trigger token:** save the GitHub token that WordPress uses to ask for a rebuild (the
`github_pat_...` value you'd otherwise paste into wp-config.php) as the repo secret
**`AB_STATIC_GH_TOKEN`**. `phase=wp-token` writes it into the site's wp-config.php through the
cPanel API, so nobody has to see it. A fine-grained token for this repo only, with
Contents: Read and write, is enough.

**Search Console:** one service account, used for every site.

1. In Google Cloud (console.cloud.google.com), pick or create a project, then APIs & Services →
   Library → enable **Google Search Console API**.
2. IAM & Admin → Service Accounts → Create (e.g. `search-console-sitemaps`). It needs no roles.
3. On the account: Keys → Add key → JSON. Paste the whole file into the repo secret
   **`GSC_SERVICE_ACCOUNT_JSON`**, then delete the downloaded file.
4. For each site, in Search Console → the property → Settings → Users and permissions →
   Add user: the account's email (`...@....iam.gserviceaccount.com`), permission **Full**.

`phase=search-console` only submits `https://<domain>/sitemap_index.xml` and reads its status back.

## Steps

| # | Who | Step |
|---|---|---|
| 1 | Claude | Run `phase=scaffold`. It writes the DNS report (reports branch) and commits `sites/<site>/` (site.env, zone-names.txt, redirects.txt, robots.txt, extra-urls.txt) and `wordpress/<site>/trigger-snippet.php` to main. |
| 2 | Claude | Inventory through the WordPress connector: pages, forms, redirects (into redirects.txt), popups, caches. Run `deploy.yml site=<site>` (staging copy at `<site>.pages.dev`, noindex) and `check.yml` (add `disclaimer=yes` if the site has a disclaimer popup). |
| 3 | Claude | Run `phase=cpanel-prep confirm=<domain>`: TTL 300 on @ A, www, mail A, MX, SPF, DKIM, autodiscover, autoconfig (values unchanged, read back), and `wp.<domain>` on the site's folder. It prints when the old TTL has run out (usually 4 hours). |
| 4 | Claude | Run `phase=zone confirm=<domain>`. It adds the new wp.* names to zone-names.txt, builds the zone file from the current nameserver, creates the zone (Free, no auto-scan), imports it with every record DNS only, and runs the compare. Needs 0 differences. Note the two Cloudflare nameservers it prints. |
| 5 | Claude, **you approve** | Through the WordPress connector: UpdraftPlus database backup (or you press Backup Now in UpdraftPlus), then the privileged search-replace `https://<domain>` → `https://wp.<domain>` (plain and JSON-escaped). **You approve the run in wp-admin.** |
| 6 | **You** | **cPanel → File Manager →** `.htaccess` in the site's folder: add the block below (noindex for wp. only). |
| 7 | Claude | Set `LIVE=true` in `sites/<site>/site.env`, commit, run `deploy.yml site=<site>`. Save `wordpress/<site>/trigger-snippet.php` in WPCode through the connector, **inactive**. |
| 8 | **You** | **Hostinger → Domains → Nameservers:** the two Cloudflare nameservers from step 4. Tell Claude when done. |
| 9 | Claude | When the zone is active: `phase=golive confirm=<domain>`. Cloudflare: Pages custom domains for @ and www, www → root 301, CalDAV/CardDAV SRVs → mail.<domain>. cPanel: the old zone's @ A → Cloudflare's IPs, TTL 300 (for resolvers still on the old nameservers). Then `check.yml site=<site>` on / and one inner page. |
| 10 | Claude, then **you** | Claude runs `phase=wp-token confirm=<domain>` (adds the token line to wp-config.php; backup in your home folder, outside the web root). Then **you** switch the WPCode snippet from step 7 on. |
| 11 | **You** | Reconnect the site's WordPress connector at `https://wp.<domain>` (it loses its sign-in when the URL changes). |
| 12 | **You** | Test email both ways: send to and from an address on the domain. |
| 13 | Claude, then **you** | Claude runs `phase=search-console confirm=<domain>` (submits `/sitemap_index.xml`). **You** remove sitemaps in Search Console that no longer exist. **Cloudflare:** AI Crawl Control (nothing blocked, Bot Preference Sync off), Web Analytics, optional DMARC Management. **cPanel SSL/TLS Status:** exclude the names Cloudflare now serves from AutoSSL if it starts failing. |

`.htaccess` block for step 6 (replace the domain):

```apache
<If "%{HTTP_HOST} == 'wp.example.com'">
  Header always set X-Robots-Tag "noindex, nofollow"
</If>
```

`phase=status` is read-only and safe at any time (Cloudflare and cPanel). `phase=compare` re-runs
the DNS comparison.

## Brief to start the next migration

Paste this into Claude Code, with the blanks filled in:

```text
Migrate <domain> (site name <site>) from WordPress on cPanel to Cloudflare Pages, following
docs/MIGRATION-CHECKLIST.md in aborwankar/AB-Website-Test-1. Use only the <Site name> WordPress
connector and GitHub. No browser.

Approved up front, no need to ask again:
1. Commits to main under sites/<site>/ and wordpress/<site>/ (and site.env LIVE=true at step 7);
   running migrate.yml (scaffold, status, compare), deploy.yml, check.yml and the DNS workflows.
2. Reading the site through the connector.
3. migrate.yml phase=cpanel-prep for <domain> (TTLs to 300, values unchanged; wp.<domain> subdomain).
4. migrate.yml phase=zone for <domain> (new Free Cloudflare zone, every record DNS only).
5. Through the connector: UpdraftPlus database backup, then the privileged search-replace
   https://<domain> -> https://wp.<domain> (I still approve it in wp-admin), and saving the
   deploy-trigger snippet in WPCode switched off.
6. Once I say the nameservers are switched: migrate.yml phase=golive for <domain> (Cloudflare
   domains, redirect and SRVs; old cPanel zone's @ A to Cloudflare), then phase=wp-token
   (token line in wp-config.php from the repo secret) and phase=search-console (sitemap submit).

Not approved: deleting anything, changing mail records, anything that costs money, signing in
anywhere in a browser. Ask me first for those.

I'll do steps 6, 8, 11 and 12 myself, plus switching the snippet on (10) and the dashboard
settings in 13. Tell me in one line when each one is due, and keep
updates short.
```

## Running it cheaply

- Use Claude Code (terminal or claude.ai/code) on a smaller model, such as Sonnet. The work is
  mostly running workflows and small edits; the larger model isn't needed.
- Switch on only the target site's WordPress connector (plus GitHub). Every connector's tools are
  loaded into each turn, so the other sites' connectors cost tokens even when unused.
- No browser: every page view in a browser is a screenshot, which is the most expensive step. The
  workflows and the hand steps above replace it.
- One brief with the approvals up front (above) saves a round trip for each step.
