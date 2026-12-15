#!/usr/bin/env bash
# Makes sites/<site>/ and wordpress/<site>/ for a new site from the borwankarlaw.com files.
# Never overwrites: stops if sites/<site>/ exists. Run from the repo root.
# Usage: scaffold.sh <site> <domain> <names_file>
set -euo pipefail
S="$1"; D="$2"; NAMES="$3"
[ -e "sites/$S" ] && { echo "sites/$S already exists; not touching it"; exit 1; }
mkdir -p "sites/$S" "wordpress/$S"
cat > "sites/$S/site.env" <<ENV
# Settings deploy.yml and check.yml read for $D (no case needed in the workflows).
# LIVE=false: staging copy of https://$D at $S.pages.dev, noindex.
# LIVE=true (set at go-live, after the search-replace to wp.$D): wp.$D -> https://$D.
DOMAIN=$D
PAGES_PROJECT=$S
LIVE=false
# Extra mirror.py --replace pairs, |-separated (OLD=NEW|OLD=NEW). Usually empty.
EXTRA_REPLACES=
ENV
{ echo "# Every hostname in the $D zone on its current nameservers, from migrate.yml (scaffold) on $(date -u +%F)."
  echo "# Used by dns-compare.yml and migrate.yml (zone). Mail records stay on the cPanel server."
  cat "$NAMES"; } > "sites/$S/zone-names.txt"
cat > "sites/$S/redirects.txt" <<TXT
# Redirects for $D (static site), one per line:  /old-path/  /new-path-or-URL  code
# Copy every active rule from Rank Math -> Redirections (or the site's redirect plugin), with and without the trailing slash.
TXT
cat > "sites/$S/extra-urls.txt" <<TXT
# Extra pages or files the exporter should always fetch for $D, one per line.
/page-sitemap.xml
TXT
sed "s/borwankarlaw\.com/$D/g" sites/borwankarlaw/robots.txt > "sites/$S/robots.txt"
sed -e "s/borwankarlaw\.com/$D/g" -e "s/'borwankarlaw'/'$S'/g" \
  -e "s|// LiteSpeed Cache is active on this site (no-op if absent)|// no-op if LiteSpeed Cache is absent|" \
  wordpress/borwankarlaw/trigger-snippet.php > "wordpress/$S/trigger-snippet.php"
echo "Made sites/$S/ and wordpress/$S/"
