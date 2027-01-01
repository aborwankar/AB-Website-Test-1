# SITE_CONFIG: prenupindia.com

Last updated 27 Dec 2026. Shared build setup: `docs/SITES-CONTEXT.md`. History: `HISTORY.md`.

## Setup
| Item | Value |
|---|---|
| Public site | https://prenupindia.com (Cloudflare Pages project `prenupindia`) |
| Edited in | WordPress + Elementor at wp.prenupindia.com |
| Build | `deploy.yml` runs `scripts/mirror.py` (settings in `sites/prenupindia/site.env`, `LIVE=true`) |
| Publish | Publishing in WordPress triggers the WPCode deploy snippet, live ~5 min later |
| Publish checks | A publish stops, and the live site stays as it is, when a page lacks its styles or the footer's card styles. A failed export is retried by itself: at most 3 attempts, none when a newer export is waiting (`try-again` job in `deploy.yml`) |
| Per-site files | `sites/prenupindia/` (redirects, robots, `_routes.json`, `functions/`), `wordpress/prenupindia/` |

LiteSpeed Cache is off; the build does its work (`BUILD_ARGS` in `site.env`: merged stylesheet, deferred scripts, no emoji script).
The form step (`frozen-forms.json`) also works on unminified HTML.
Oracle move: see `docs/HOSTING-NOTES.md`.

## Rules
- Ask before deleting anything. Keep the design unchanged. Never handle passwords, tokens or keys.
- No changes to WordPress, Cloudflare or this repo's deploy without the owner's go-ahead.
- Claude creates and edits snippets through the site's WordPress connector. Show the change and get a go before changing anything live. Each snippet starts with its WPCode title.
- Prenup India is not a law firm. Form entries are never deleted.
- WordPress changes are made in WordPress, not by PR. Update an existing snippet before writing a new one. Before re-running a failed deploy, confirm which site it is for.

## Snippets
Must stay on:
- 9380 "Hero image preload at top of head (front page) - By Claude" (also prints the viewport tag first, so phones load only the phone image)
- 10059 "One meta description per page - By Claude"
- 10062 "Home page schema: package prices, no site search - By Claude" (holds the Shagun and Aashirwad prices: update them here when prices change)
- 10064 "Load off-screen images only when needed - By Claude" (adds lazy loading to Elementor images, except the menu logo and images that already set their loading)
- 9402 "Web3Forms for static site - By Claude"
- 9403 deploy trigger
- 9405 disclaimer popup
- 9534 "Faster page loads (replaces Speculative Loading) - By Claude"
- 9535 "PI Form Dropdown Arrow (Query Type) - By Claude"
- 9539 "PI Blog Grid (replaces Essential Addons) - By Claude"
- 9562 "PI Contact and Subscribe Forms (replaces Ninja Forms) - By Claude"
- 9569 "PI Enquiries Page (replaces Ninja Forms submissions) - By Claude"
- 9591 "PI Enquiries Copy (live forms to WordPress) - By Claude"
- 9746 "PI Blog Post Features (index, date, share, spacing) - By Claude"
- 9785 "PI FAQ Page (open in place, search, FAQPage data) - By Claude"
- 9786 "PI FAQ Page Extras (popular, partner, next step, related) - By Claude"
- 9996 "PI Sign-Up Forms (replaces Google Forms) - By Claude"
- 10139 "PI UCC Tracker List (states, approval, history) - By Claude"
- 10140 "PI UCC Tracker Page (map, cards, FAQ, Google data) - By Claude"
- 10184 "PI UCC Tracker Link on FAQ - By Claude"

/ucc-tracker/ (page 10177) and its /map/ and /card/ pages must stay published: other sites frame them.

Never publish drafts 9536, 9541, 9545, 9555, 9558, 9565, 9740 or 9780.

## Sign-up pages
| Page | WordPress ID | Address |
|---|---|---|
| Aashirwad | 5784 | /aashirwad-signup/ |
| Shagun | 5804 | /shagun-signup/ |
| Teej | 5826 | /teej-signup/ |
| Postnup | 8754 | /postnup-signup/ |
| Gift | 5430 | /gift-signup/ |
| NRI | 10002 | /nri-signup/ |

- Form: snippet 9996, shortcode `[pi_signup package="aashirwad"]`. Titles, package cards and "What happens next" are Elementor widgets. Teej's black and gold styles are HTML widget `b74d92c` on page 5826.
- Codes: Cloudflare Worker `pni-signup` (pni-signup.aborwankar.workers.dev), D1 `pni-signup`, emails through Resend (secret held in Cloudflare). Source is in Cloudflare only.
- Confirmed sign-ups go to hello@prenupindia.com and to WordPress Enquiries (snippet 9569, every 5 min).
- They are also saved in D1 `pni-signup`, table `signups` (never delete), and listed on the "Website sign-ups" tab of /admin (see Couple forms). Delete there only hides an entry; it can be restored.
- Field names in the snippet and the Worker must match. The Worker requires "Date of marriage" (except Gift) and two different partner emails.
- After editing 9996: clear the cache for the six pages, wait for any `deploy.yml` run to finish (clearing during a run can fail it), and start one only if none succeeded.

## Couple forms (welcome.prenupindia.com)
- Cloudflare Worker `prenup-welcome-form`, D1 `prenup-form-db`: /bride, /groom, /admin (with /admin/call). Behind Cloudflare Access. The old workers.dev address is off.
- /admin shows couple progress, Zoom calls and website sign-ups (read from D1 `pni-signup` through binding `SIGNUPS`). There is no partner-facing progress view.
- Source and rollback copies (D1 asset rows) are in Cloudflare only.
- Never delete form answers, drafts or uploads. Unfinished forms are deleted only by the owner, by hand.

## WhatsApp codes (built, off)
- The visitor sends a prefilled WhatsApp message, and `pni-signup` checks the sender against the form's mobile. Email codes stay.
- Off until there is a spare number: Worker `WA_ON=false`, `WA_TO` empty, snippet 10067 inactive.
- Never move the existing business WhatsApp number to Meta's Cloud API: it has live chats.
- To switch on: register the spare number, set `WA_TO` and `WA_ON=true`, activate 10067, clear the six pages' cache, publish the Meta app, test with `?wa=1`.

## Templates
- Menus are HTML widgets in header template 1569, with links and prices typed in. A reworded FAQ question that a menu links to needs its link updated too.
- Desktop menu (widget 4cb5b21): the dropdowns are drawn unseen at the first mouse movement (class `prep`), so the first opening does not stutter. Closed panels are `inert`, which keeps them out of keyboard use. Keep both when editing. Undo of the 27 Dec 2026 change: revision 10066.
- The footer is one HFE template (UAE > Header & Footer Builder): Sitewide Footer (9870), which includes the package cards. The older footers (7890, 7884, 9450, 9504) are drafts.
- New pages and posts need no footer sections of their own.
- Copyright: "Copyright © 2024 - [hfe_current_year] Prenup India. All rights reserved." `yearly-rebuild.yml` redeploys every 1 January from 05:53 IST, with retries until 3 January.

## Known issues
- Home hero "Create Prenup" button should scroll to `#prenup-scroll` (Prenup Packages section). Other `#` anchors may have broken in the migration; see earlier thread.
- Draft 9425 (NRI page) still has its own footer sections: remove them before publishing.
