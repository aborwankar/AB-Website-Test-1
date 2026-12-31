# SITE_CONFIG: indusdictum.com

Last updated 31 Dec 2026. Shared build setup: `docs/SITES-CONTEXT.md`. Live since 31 Dec 2026.

## Setup
| Item | Value |
|---|---|
| Public site | https://indusdictum.com (Cloudflare Pages project `indusdictum`; www forwards) |
| Edited in | WordPress at wp.indusdictum.com (connector "Indus Dictum WordPress") |
| Theme | `indus-cover` ("The Cover"), child of `indus-light`; `theme/` |
| Build | `deploy.yml` (`site.env`: `LIVE=true`, `STRICT`, `PAIR=dictumnews`, `INCREMENTAL`) |
| Publish | Saving in WordPress rebuilds the site (snippet 50227, `wordpress/indusdictum/`) |
| Readers | Plugin "ID Readers - By Claude", Worker and D1 `indus-readers`, api.indusdictum.com (`readers/`) |
| Essay feed | Build writes `/latest-essay.json` for dictumnews.com (`essay-feed.txt`) |
| Domain | Renew by 24 Mar 2027 |

## Rules
- Ask before deleting anything. Keep the design unchanged. Never handle passwords, tokens or keys.
- Never delete the Cloudflare Bulk Redirect list `id_to_dictumnews` or its rule: it forwards moved articles to dictumnews.com.
- Moved articles stay Private here (snippet 50113; undo at wp-admin `tools.php?page=id-moved`).
- Never publish anything with a name the owner has barred (ask before adding old articles back).

## Essay fields ("Indus Dictum" box)
Lead story, cover colour, cover (picture / drawn / special), key sentence (shown only if word for word in the essay),
question, reply to, no alert. Writer role is on the user's profile.

## Switches and way back
- Alerts on or off: wp-admin Settings > ID Readers; the public site shows the change from its next full build.
- Way back to the old look: activate "Indus Dictum Light".

## Snippets that stay on
7 picture sizes, 8 cron door, 50062 news sitemap, 50078 cron lock, 50109 site icon, 50113 hide moved articles,
50114 theme fade, 50227 deploy trigger.
