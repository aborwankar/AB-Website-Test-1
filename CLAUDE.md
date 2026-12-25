# CLAUDE.md

This repo exports WordPress sites (edited at wp.<domain>) to static Cloudflare Pages sites.
Read `sites/<site>/SITE_CONFIG.md` for the site you're working on. Open `docs/SITES-CONTEXT.md` only
for build or publishing work, and `docs/HOSTING-NOTES.md` only for DNS, mail, SSL or the Oracle move.
Per-site history: `sites/<site>/HISTORY.md`, `sites/dictummedia/GO-LIVE.md`,
`sites/ankurborwankar/MIGRATION-RECORD.md`.
Moving another site: `docs/MIGRATION-CHECKLIST.md` (workflow `migrate.yml`).

Key rules: never handle passwords/tokens/keys; ask before deleting anything; keep the design
unchanged; edit snippets through the WordPress connector (WPCode title at the top); dispatch
workflows via REST (`gh api ... /dispatches`), GraphQL is blocked; repo variables can't be read,
so dictummedia's defaults live in the workflow YAML.
