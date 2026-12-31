# Phase 3 notes: restore the editing copies on the Oracle server

Not started. Needs the owner's yes before any restore or DNS change.

## Sites on the server (7)
wp.ankurborwankar.com, wp.dictummedia.com, wp.borwankarlaw.com, wp.prenupindia.com,
mcb.dictummedia.com (editing copy of mcborwankar.com), wp.indusdictum.com, wp.dictumnews.com.
The public copies of indusdictum.com and dictumnews.com are on Cloudflare Pages and do not move.

## Restore, per site
- Database: all tables. Keep each `$table_prefix` (random, not `wp_`).
- Uploads: take the whole WordPress folder (it sits outside `public_html`), not uploads alone.
- Do not delete or regenerate pictures during the move.
- `wp-config.php`: carry over `AB_STATIC_GH_TOKEN` without printing it. Without it, saving no longer rebuilds the public site.
- Keep the database whole: snippets, settings, reader service keys and connector logins live there.
- Keep Private posts. Some moved articles stay Private until a separate decision.
- Own plugins: dictumnews and indusdictum each have the "ID Readers" plugin; dictumnews also has "DN Ad Places". Restore them with the site.
- Themes: indusdictum uses `indus-cover` with parent `indus-light`; dictumnews uses `dictum-news-light`.

## Checks after each switch
1. wp-admin logs in and the connector answers ("Indus Dictum WordPress" / "Dictum News WordPress" for those two sites).
2. Response header `X-Robots-Tag: noindex, nofollow` is present.
3. Scheduled jobs run: system cron and the Cloudflare timer `wordpress-cron-timer`.
4. Saving one article rebuilds the public site.
5. A test comment arrives for approval (Settings > ID Readers > Collect now).
6. Rebuilds still finish: indusdictum and dictumnews never build at the same time (`PAIR` in `sites/*/site.env`).
7. WordPress mail (password reset) sends. `setup.sh` sets up no mail yet.

Email: contact@ addresses for these two domains are on Cloudflare Email Routing. No mailboxes move.
Never delete the Cloudflare Bulk Redirect list `id_to_dictumnews`.

## DNS and certificates (at the switch, after the owner's yes)
- Two origin certificates: `certs/wp.indusdictum.com.pem`, `certs/wp.dictumnews.com.pem`.
- Two `wp.` DNS records; SSL mode Full (strict).
