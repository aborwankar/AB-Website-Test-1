# Moving the next site: checklist

The scripted way to move a WordPress site on the cPanel server to Cloudflare Pages, built from
the borwankarlaw.com move (15 Dec 2026). Background and lessons: `docs/SITES-CONTEXT.md`.

**Who does what:** **You** = steps that need your sign-in (about 15 minutes in all).
**Claude** = Claude Code with this repo and the site's WordPress connector.
**Workflow** = `.github/workflows/migrate.yml` (Actions → "Migrate a site to Cloudflare"),
inputs `site` (short name, e.g. `prenupindia`), `domain`, `phase`, and `confirm` (the domain again,
for `zone` and `golive`).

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

## Steps

| # | Who | Step |
|---|---|---|
| 1 | Claude | Run `phase=scaffold`. It writes the DNS report (reports branch) and commits `sites/<site>/` (site.env, zone-names.txt, redirects.txt, robots.txt, extra-urls.txt) and `wordpress/<site>/trigger-snippet.php` to main. |
| 2 | Claude | Inventory through the WordPress connector: pages, forms, redirects (into redirects.txt), popups, caches. Run `deploy.yml site=<site>` (staging copy at `<site>.pages.dev`, noindex) and `check.yml`. |
| 3 | **You** | **cPanel → Zone Editor:** set TTL 300 on @ A, www, mail A, MX, SPF TXT, DKIM TXT, autodiscover, autoconfig. **cPanel → Domains:** create `wp.<domain>` with the same document root; AutoSSL. Then wait out the old TTL (usually 4 hours). |
| 4 | Claude | Run `phase=zone confirm=<domain>`. It adds any new names (wp.*) to zone-names.txt, builds the zone file from the current nameserver, creates the zone (Free, no auto-scan), imports it with every record DNS only, and runs the compare. Needs 0 differences. Note the two Cloudflare nameservers it prints. |
| 5 | Claude, **you approve** | UpdraftPlus database backup, then the privileged search-replace `https://<domain>` → `https://wp.<domain>` (plain and JSON-escaped). **You approve the run in wp-admin.** |
| 6 | **You** | **cPanel → File Manager →** `.htaccess` in the site's folder: add the block below (noindex for wp. only). |
| 7 | Claude | Set `LIVE=true` in `sites/<site>/site.env`, commit, run `deploy.yml site=<site>`. |
| 8 | **You** | **Hostinger → Domains → Nameservers:** the two Cloudflare nameservers from step 4. Tell Claude when done. |
| 9 | Claude | When the zone is active: `phase=golive confirm=<domain>` (Pages custom domains for @ and www, www → root 301, CalDAV/CardDAV SRVs → mail.<domain>). Then `check.yml site=<site>` on / and one inner page. |
| 10 | **You** | **cPanel → Zone Editor (old zone):** @ A → the two Cloudflare IPs Claude gives you, TTL 300 (for resolvers still on the old nameservers). |
| 11 | **You** | **WPCode:** paste `wordpress/<site>/trigger-snippet.php` (title on its first line), activate. **wp-config.php** (above "That's all, stop editing!"): `define( 'AB_STATIC_GH_TOKEN', 'github_pat_...' );` |
| 12 | **You** | Reconnect the site's WordPress connector at `https://wp.<domain>` (it loses its sign-in when the URL changes). |
| 13 | **You** | Test email both ways: send to and from an address on the domain. |
| 14 | **You** | **Search Console:** submit `/sitemap_index.xml`, remove sitemaps that no longer exist. **Cloudflare:** AI Crawl Control (nothing blocked, Bot Preference Sync off), Web Analytics, optional DMARC Management. **cPanel SSL/TLS Status:** exclude the names Cloudflare now serves from AutoSSL if it starts failing. |

`.htaccess` block for step 6 (replace the domain):

```apache
<If "%{HTTP_HOST} == 'wp.example.com'">
  Header always set X-Robots-Tag "noindex, nofollow"
</If>
```

`phase=status` is read-only and safe at any time. `phase=compare` re-runs the DNS comparison.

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
3. migrate.yml phase=zone for <domain> (new Free Cloudflare zone, every record DNS only).
4. UpdraftPlus database backup, then the privileged search-replace https://<domain> ->
   https://wp.<domain> (I still approve it in wp-admin).
5. Once I say the nameservers are switched: migrate.yml phase=golive for <domain>.

Not approved: deleting anything, changing mail records, anything that costs money, signing in
anywhere in a browser. Ask me first for those.

I'll do steps 3, 6, 8 and 10-14 myself. Tell me in one line when each one is due, and keep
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
