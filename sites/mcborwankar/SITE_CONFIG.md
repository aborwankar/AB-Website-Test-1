# SITE_CONFIG: mcborwankar.com

Last updated 25 Dec 2026. Shared build setup: `docs/SITES-CONTEXT.md`.

## Setup
| Item | Value |
|---|---|
| Public site | https://www.mcborwankar.com (Cloudflare Pages project `mcborwankar`, live since 25 Dec 2026). The root redirects to www |
| Edited in | WordPress + Elementor at mcb.dictummedia.com (temporary address; Easy MCP connector "MC Borwankar WordPress") |
| Build | `deploy.yml` site=mcborwankar (settings in `site.env`) |
| Publish | By hand: run `deploy.yml`. No deploy-trigger snippet yet |
| DNS | Cloudflare zone; registrar Hostinger. No mail records (no mailboxes yet) |
| Per-site files | `sites/mcborwankar/` (redirects, robots, extra-urls, zone-names) |

The old site is still on Wix. Don't cancel Wix until the domain and anything bought through it are safe elsewhere.
Way back: at Hostinger, set the nameservers to ns8.wixdns.net and ns9.wixdns.net, and keep the Wix plan.

## Rules
- Ask before deleting anything. Keep the design unchanged. Never handle passwords, tokens or keys.
- Keep the client's phone number, email addresses, drafts and private facts out of this repo.
- Keep every page and post address as it is.
- Add no new text about CBI work, and none that invites legal work.
- mcb.dictummedia.com stays `noindex` by the `.htaccess` header. "Discourage search engines" stays unticked,
  or the public copy carries `noindex`.
- The host's firewall blocks bursts: one WordPress writer at a time, few page loads.

## Snippets and widgets
- 193 "MCB: background, posts and links - By Claude" (CSS, includes the phone header rules).
- JavaScript snippet "MCB: send form on the same page - By Claude": handles `form.mcb-form` and `form.mcb-form-dark`.
- The Web3Forms contact form is an HTML widget on Home (101) and Contact (135).

## Templates
- UAE header 32, footer 34; menu "Main menu". Blog post template is draft 146. Page `page-not-found` is the 404 design.

## Open
- Search Console property and sitemap.
- Rename of mcb.dictummedia.com (planned with the Oracle move); the Rank Math redirect stores that address.
