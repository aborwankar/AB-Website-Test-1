# dictummedia.com → Cloudflare Pages: go-live runbook

Current state (12 Dec 2026, from `dns-report.yml`):
- Registrar Hostinger, **DNS at the host**: `ns3.777servers.com` / `ns4.777servers.com` (Hostinger DNS is not in use).
- Server IP `103.14.121.95` (also `103.14.120.119` in SPF). Server hostname (reverse DNS):
  `ns3-777m.333servers.com` → fallback cPanel `https://ns3-777m.333servers.com:2083` (ask the host to confirm).
- The .com registry caches the NS delegation for **2 days** (TTL 172800, can't be lowered). That is why some
  providers kept the old nameservers last time → step E below.

## Records Cloudflare must have (compare with your Zone Editor export line by line)

All **DNS only (grey cloud)**, value `103.14.121.95` unless shown. TTL: Auto is fine.

| Type | Name | Value |
|---|---|---|
| MX | @ | `0 mail.dictummedia.com` |
| TXT | @ | `v=spf1 ip4:103.14.120.119 ip4:103.14.121.95 +a +mx +include:websitewelcome.com +include:sender.zoho-books.in ~all` |
| TXT | @ | `google-site-verification=y8Q_KEb3bQiMrcZ4CFXj0W-DkWxX6_9EP-ni1fO7Jdg` |
| TXT | @ | `zoho-verification=zb71799434.zmverify.zoho.in` |
| TXT | default._domainkey | `v=DKIM1; k=rsa; p=MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAudc6EHgM…L9wIDAQAB;` (full key from the export; must match exactly) |
| TXT | _dmarc | `v=DMARC1; p=none;` |
| A | mail, webmail, cpanel, whm, webdisk, cpcalendars, cpcontacts, autodiscover, autoconfig, ftp | 103.14.121.95 |
| CNAME | imap, pop, smtp | `mail.dictummedia.com` |
| A | **wp** (new, step 2) | 103.14.121.95 |
| A | borwankarlaw, www.borwankarlaw, prenupindia, www.prenupindia, bobokart, www.bobokart, ankurborwankar, www.ankurborwankar | 103.14.121.95 (cPanel addon-domain hostnames) |
| TXT | borwankarlaw, prenupindia, bobokart, ankurborwankar | `v=spf1 ip4:103.14.120.119 ip4:103.14.121.95 +a +mx +ip4:119.18.49.66 ~all` |
| SRV | _autodiscover._tcp | `0 0 443 cpanelemaildiscovery.cpanel.net` |
| SRV | _caldav._tcp / _carddav._tcp | `0 0 2079 …` ⚠ see note |
| SRV | _caldavs._tcp / _carddavs._tcp | `0 0 2080 …` ⚠ see note |
| TXT | _acme-challenge, _cpanel-dcv-test-record | copy as exported (AutoSSL leftovers, harmless) |

⚠ The four CalDAV/CardDAV SRV records point at `dictummedia.com`, which will become Cloudflare. Cloudflare
does not pass ports 2079/2080, so set their target to **`mail.dictummedia.com`** (same server). This is the only
mail-related value that changes; it only matters if anyone syncs cPanel calendars/contacts.

Not in Cloudflare's DNS list: `@` and `www`. Pages creates those when you add the custom domains (step C).
Anything in your export that's missing from this table: add it as-is, grey cloud.

## The day before
1. cPanel → Zone Editor (dictummedia.com): set TTL **300** on @, www, mail, MX, SPF, DKIM, DMARC, autodiscover, autoconfig.
2. Send and receive a test email on contact@dictummedia.com (from Gmail and back). Note the time.

## Go-live (in this order)
**A. Move WordPress to wp.** (you enable Easy MCP Privileged tools, I run, you disable and reconnect at wp.)
```
wp search-replace 'http://sh118.global.temp.domains/~dictumme'  'https://dictummedia.com' --all-tables
wp search-replace 'https://sh118.global.temp.domains/~dictumme' 'https://dictummedia.com' --all-tables
wp search-replace 'http:\/\/sh118.global.temp.domains\/~dictumme' 'https:\/\/dictummedia.com' --all-tables
wp search-replace '@sh118.global.temp.domains' '@dictummedia.com' --all-tables
wp search-replace 'https://dictummedia.com'   'https://wp.dictummedia.com'   --all-tables
wp search-replace 'https:\/\/dictummedia.com' 'https:\/\/wp.dictummedia.com' --all-tables
```
(dry run first each time. Line 4 fixes the broken contact@/careers@/legal@ addresses. Lines 5–6 use `https://`, so
email addresses such as contact@dictummedia.com stay the same). Then clear Elementor + WP-Optimize caches.

**B. .htaccess.** Paste at the top of `public_html/.htaccess` (affects only wp.dictummedia.com):
```apache
# BEGIN wp.dictummedia.com noindex
<IfModule mod_headers.c>
  <If "%{HTTP_HOST} == 'wp.dictummedia.com'">
    Header always set X-Robots-Tag "noindex, nofollow"
  </If>
</IfModule>
# END wp.dictummedia.com noindex
```
Then check that borwankarlaw.com, prenupindia.com and wp.ankurborwankar.com still load.

**C. Deploy + domains.** I flip the dictummedia defaults in `deploy.yml`/`check.yml` to
`wp.dictummedia.com → https://dictummedia.com, noindex=false` and run the export. You: Pages project
`dictummedia` → Custom domains → add `dictummedia.com` and `www.dictummedia.com`. Rules → Redirect Rules →
`www.dictummedia.com/*` → `https://dictummedia.com/${1}`, 301, keep query string.

**D. Nameservers.** First check the Cloudflare DNS list against your export one last time (all grey except @/www).
Then Hostinger → Domains → dictummedia.com → Nameservers → Cloudflare's two nameservers.

**E. Old zone, for resolvers that still ask the old nameservers.** cPanel Zone Editor (dictummedia.com): change only
the `@` A record (and `www` if it's an A record) to the two Cloudflare IPv4 addresses that
`dig dictummedia.com @<cloudflare-ns>` returns (I'll give you them), TTL 300. Leave mail, cpanel, wp and every other record alone.

**After:** test email again (send + receive), I run `dns-report.yml` and `check.yml`, then Search Console sitemap,
Cloudflare Web Analytics, AI Crawl Control, DMARC Management.

Expected and harmless: AutoSSL warnings for dictummedia.com / www (they're now served by Cloudflare). wp. and mail.
must keep renewing (they still point at the server, so HTTP validation works).
