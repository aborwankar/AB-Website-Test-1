# SITE_CONFIG: borwankarlaw.com

Context for people and AI assistants working on this site. Verify before relying on it.
Last updated 22 Dec 2026. Shared setup: `docs/SITES-CONTEXT.md`.

## Setup
| Item | Value |
|---|---|
| Public site | https://borwankarlaw.com (Cloudflare Pages project `borwankarlaw`, static since 15 Dec 2026) |
| Edited in | WordPress + Elementor at wp.borwankarlaw.com (Easy MCP connector "Borwankar Law WordPress") |
| Build | `deploy.yml` site=borwankarlaw (settings in `sites/borwankarlaw/site.env` since 21 Dec 2026) |
| Publish | WPCode deploy-trigger snippet (`wordpress/borwankarlaw/trigger-snippet.php`), live ~5 min later |
| Per-site files | `sites/borwankarlaw/` (redirects, robots, extra-urls, zone-names) |

## Rules
- `/book` is a real consultation booking page: test it after every change.
- Ignore the "DM Site Footer 20231216" Elementor template.
- Ask before deleting anything. Keep the design unchanged.
- Snippets carry their WPCode title at the top; the owner pastes them (connector can't update wpcode snippets).
- Never handle passwords, tokens or keys. PRs: owner merges. Deploy only main to production.

## Status (18 Dec 2026)
- `/`, `/book/`, `/sitemap_index.xml` 200; unknown path 404.
- Home HTML already has: hero image preload (mobile + desktop), inline SVG icons, disclaimer popup, `static-export` meta.
- Home has no forms. Stylesheets are merged by the build (`BUILD_ARGS` in `site.env`, 22 Dec 2026), so LiteSpeed Cache can be off.
- 404 double header fixed (ElementsKit Lite Header Footer module off). See project memory.
- Known gap: no Search Console service account yet (`GSC_SERVICE_ACCOUNT_JSON`).

## Oracle move (status 22 Dec 2026)
- Phase 1 inventory done. This domain has 6 mailboxes on the shared cPanel account; all forward off-server.
- Still on cPanel: WordPress (until Phase 3) and mail (until Phase 4). Oracle server setup is in `server/oracle/`; VM not yet created (Phase 2).
- Database for this site is not yet mapped; that happens during the Phase 3 restore.
