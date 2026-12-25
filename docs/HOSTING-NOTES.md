# Hosting notes: moving a site, AutoSSL, Oracle move

For DNS, mail, SSL or Oracle move work. Moved from `docs/SITES-CONTEXT.md` on 25 Dec 2026.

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

