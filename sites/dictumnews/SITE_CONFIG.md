# SITE_CONFIG: dictumnews.com

Last updated 31 Dec 2026. Shared build setup: `docs/SITES-CONTEXT.md`. Live since 31 Dec 2026.

## Setup
| Item | Value |
|---|---|
| Public site | https://dictumnews.com (Cloudflare Pages project `dictumnews`; www forwards) |
| Edited in | WordPress at wp.dictumnews.com (connector "Dictum News WordPress") |
| Theme | `dictum-news-light` (`theme/`); ad places plugin in `plugins/dn-ad-places` |
| Build | `deploy.yml` (`site.env`: `LIVE=true`, `STRICT`, `PAIR=indusdictum`, `INCREMENTAL`) |
| Publish | Saving in WordPress rebuilds the site (snippet 34112, `wordpress/dictumnews/`) |

## App, alerts, essay block
- Snippets 34116 (Indus Dictum essay, from `indusdictum.com/latest-essay.json`) and 34117 (app and alerts). Public files in `static/`.
- Readers: plugin "ID Readers - By Claude" 1.4, Worker and D1 `dictum-readers`, api.dictumnews.com.
- Alerts on or off: wp-admin Settings > ID Readers. Top news alerts only for posts ticked "Alert as Top news".

## Rules
- Ask before deleting anything. Keep the design unchanged. Never handle passwords, tokens or keys.
- Old indusdictum.com article addresses forward here through the Cloudflare Bulk Redirect list `id_to_dictumnews`. Never delete it.
- Never publish anything with a name the owner has barred.

## Snippets that stay on
8 picture sizes, 9 cron door, 10 cron lock, 11 news sitemap, 13 site icon, 34007 newswire schema,
34012 share picture, 34029 paper and theme fade, 34112 deploy trigger,
34116 essay block, 34117 app and alerts.
