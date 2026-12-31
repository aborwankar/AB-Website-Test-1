# Readers' service (both Indus Dictum and Dictum News)

One code, one install per site. Nothing about readers is shared between the sites.

| | Indus Dictum | Dictum News |
| --- | --- | --- |
| Worker and D1 | `indus-readers` | `dictum-readers` |
| Address | api.indusdictum.com | api.dictumnews.com |
| Turnstile widget, Brevo key and list | own | own |

- `worker.js`, `schema.sql`: the Worker and its database. Run `schema.sql` again after an update; it only adds what is missing.
- `alerts.js`: web push alerts. The Worker is two files, `worker.js` and `alerts.js`; upload both.
- `id-readers/`: the WordPress plugin "ID Readers - By Claude" (upload as a zip). It takes the name from Site Title, and the addresses from the Site Address without `wp.`.
- Vars: `SITE_NAME`, `DOMAIN`, `MAILS_A_DAY` (120 on each site: Brevo's free 300 a day covers both), `BOX`, `GOOGLE_CLIENT`, `TURNSTILE_SITE`, `FROM`, `BREVO_LIST`. Without `SITE_NAME` and `DOMAIN` the Worker is Indus Dictum's.
- Secrets (owner enters them in the Cloudflare dashboard): `BREVO_KEY`, `TURNSTILE_SECRET`.
- Polls: the "Poll" block, on only where Settings > ID Readers has polls switched on (Dictum News).
- Dictum News: the snippets `dn-alerts.php` and `dn-essay.php` (in `sites/dictumnews/snippets/`) and its public files in `sites/dictumnews/static/`. Topics are `section:top` and `section:<slug>`.
