# CLAUDE.md

This repo exports WordPress sites (edited at wp.<domain>) to static Cloudflare Pages sites.
Read `docs/SITES-CONTEXT.md` first: sites, how publishing works, repo map, the owner's working
rules, the migration checklist and the AutoSSL notes. Per-site history:
`sites/dictummedia/GO-LIVE.md`, `sites/ankurborwankar/MIGRATION-RECORD.md`.
Moving another site: `docs/MIGRATION-CHECKLIST.md` (workflow `migrate.yml`).

Key rules: never handle passwords/tokens/keys; ask before deleting anything; keep the design
unchanged; snippets carry their WPCode title at the top and the owner pastes them; dispatch
workflows via REST (`gh api ... /dispatches`), GraphQL is blocked; repo variables can't be read,
so dictummedia's defaults live in the workflow YAML.
