# Temporary staging folder — delete after the two workflow files are applied

The GitHub App writing to this repo has **Contents** permission but **not** the
**Workflows** permission, so it cannot create or edit anything under
`.github/workflows/` (GitHub blocks that for every write API without that
permission). The two borwankarlaw.com workflow updates are therefore staged here
as ordinary files.

## What to do (either option)

**Option A — grant the permission, then have the assistant move them:**
repo → Settings → Applications → Installed GitHub Apps → the app's permissions
need *Workflows: Read and write* (change at install/organization level). Then ask
the assistant to move both files into `.github/workflows/` and delete this folder.

**Option B — two-minute manual copy (no permissions needed):**
1. Open `deploy.yml` here → copy all contents.
2. In GitHub, open `.github/workflows/deploy.yml` → pencil (Edit) → select all,
   paste → Commit (to this branch, `borwankarlaw-pipeline`).
3. Repeat for `check.yml` → `.github/workflows/check.yml`.
4. Delete this folder (or ask the assistant to).

Both files are the complete, final versions — they replace the existing ones
wholesale. The changes vs. what is on `main` are only:
- `deploy.yml`: adds `borwankarlaw` to the site choices and a `borwankarlaw)`
  case in the Site settings step (test-phase defaults in the YAML, go-live
  values in the comment).
- `check.yml`: adds a `borwankarlaw)` comparison case
  (`borwankarlaw.com` vs `borwankarlaw.pages.dev`, leak check `wp.borwankarlaw.com`)
  and updates the site-choice description.

After that, the branch is complete and can be merged into `main`.
