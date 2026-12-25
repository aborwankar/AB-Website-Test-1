#!/usr/bin/env bash
# Cloudflare API steps of a site migration. Needs CF_TOKEN, CF_ACCOUNT (env), curl, jq.
# Usage: cf.sh <phase> <site> <domain> [zonefile]
#   status  read-only: zone status, nameservers, records, proxied names, Pages domains, redirect
#   zone    create the zone (Free, no auto-scan) if missing; import the zone file with every
#           record DNS only. If the zone already has records, import only the ones it lacks
#           (zonediff.py; nothing is deleted). Prints the nameservers.
#   golive  needs the zone active (nameservers switched): Pages custom domains for @ and www
#           (proxied CNAMEs to <project>.pages.dev), www->root 301 Redirect Rule, and
#           CalDAV/CardDAV SRV records at the apex repointed to mail.<domain>.
# Writes "ns=<one Cloudflare nameserver>" to $GITHUB_OUTPUT when set.
set -euo pipefail
PHASE="$1"; SITE="$2"; D="$3"; ZFILE="${4:-}"
API=https://api.cloudflare.com/client/v4
PROJECT=""; [ -f "sites/$SITE/site.env" ] && PROJECT=$(sed -n 's/^PAGES_PROJECT=//p' "sites/$SITE/site.env" | head -1)
PROJECT=${PROJECT:-$SITE}  # older sites (no site.env) use the site name as the Pages project

cf() { # cf METHOD PATH [json]  -> prints body; fails on success=false
  local m="$1" p="$2" body
  if [ $# -ge 3 ]; then body=$(curl -sS -X "$m" "$API$p" -H "Authorization: Bearer $CF_TOKEN" -H "Content-Type: application/json" --data "$3")
  else body=$(curl -sS -X "$m" "$API$p" -H "Authorization: Bearer $CF_TOKEN"); fi
  if [ "$(jq -r '.success' <<<"$body")" != "true" ]; then echo "Cloudflare API $m $p failed: $(jq -c '.errors' <<<"$body")" >&2; return 1; fi
  printf '%s' "$body"
}
zone_id() { cf GET "/zones?name=$D&account.id=$CF_ACCOUNT" | jq -r '.result[0].id // empty'; }
records() { cf GET "/zones/$1/dns_records?per_page=5000$2"; }
say_ns() { local z; z=$(cf GET "/zones/$1"); echo "Zone $D: status $(jq -r .result.status <<<"$z"), nameservers $(jq -r '.result.name_servers|join(" ")' <<<"$z")"
  [ -n "${GITHUB_OUTPUT:-}" ] && echo "ns=$(jq -r '.result.name_servers[0]' <<<"$z")" >> "$GITHUB_OUTPUT"; return 0; }

case "$PHASE" in
status)
  Z=$(zone_id); [ -z "$Z" ] && { echo "No Cloudflare zone for $D yet"; exit 0; }
  say_ns "$Z"
  R=$(records "$Z" "")
  echo "Records: $(jq '.result|length' <<<"$R"); proxied: $(jq -r '[.result[]|select(.proxied==true)|.name+" "+.type]|join(", ")' <<<"$R")"
  echo "Pages domains of $PROJECT:"; cf GET "/accounts/$CF_ACCOUNT/pages/projects/$PROJECT/domains" | jq -r '.result[]|"  "+.name+" "+.status' || true
  cf GET "/zones/$Z/rulesets/phases/http_request_dynamic_redirect/entrypoint" 2>/dev/null | jq -r '.result.rules[]?|"Redirect rule: "+(.description//"")+" | "+.expression' || echo "No Redirect Rules"
  ;;
zone)
  Z=$(zone_id)
  if [ -z "$Z" ]; then
    Z=$(cf POST /zones "$(jq -nc --arg n "$D" --arg a "$CF_ACCOUNT" '{name:$n,account:{id:$a},type:"full",jump_start:false}')" | jq -r .result.id)
    echo "Created zone $D (Free plan, no automatic record scan)"
  else echo "Zone $D already exists"; fi
  N=$(records "$Z" "" | jq '.result|length')
  if [ "$N" -eq 0 ]; then
    [ -s "$ZFILE" ] || { echo "Zone file $ZFILE missing or empty"; exit 1; }
    body=$(curl -sS -X POST "$API/zones/$Z/dns_records/import" -H "Authorization: Bearer $CF_TOKEN" \
      -F "file=@$ZFILE" -F "proxied=false")
    [ "$(jq -r .success <<<"$body")" = "true" ] || { echo "Import failed: $(jq -c .errors <<<"$body")"; exit 1; }
    echo "Imported: $(jq -c '.result|{recs_added,total_records_parsed}' <<<"$body")"
    # Belt and braces: nothing may be proxied before go-live
    for id in $(records "$Z" "&proxied=true" | jq -r '.result[].id'); do
      cf PATCH "/zones/$Z/dns_records/$id" '{"proxied":false}' >/dev/null; echo "Set record $id to DNS only"; done
  else
    # The zone was made earlier (perhaps with Cloudflare's own record scan): add only what it lacks
    echo "Zone already has $N records; comparing with the zone file"
    [ -s "$ZFILE" ] || { echo "Zone file $ZFILE missing or empty"; exit 1; }
    records "$Z" "" > /tmp/cf-records.json
    python3 -I "$(dirname "$0")/zonediff.py" "$ZFILE" /tmp/cf-records.json > /tmp/missing.zone
    if [ -s /tmp/missing.zone ]; then
      body=$(curl -sS -X POST "$API/zones/$Z/dns_records/import" -H "Authorization: Bearer $CF_TOKEN" \
        -F "file=@/tmp/missing.zone" -F "proxied=false")
      [ "$(jq -r .success <<<"$body")" = "true" ] || { echo "Import failed: $(jq -c .errors <<<"$body")"; exit 1; }
      echo "Imported the missing records: $(jq -c '.result|{recs_added,total_records_parsed}' <<<"$body")"
    else
      echo "Nothing missing"
    fi
    # Before the nameservers move, keep every record DNS only (golive proxies @ and www to Pages)
    if [ "$(cf GET "/zones/$Z" | jq -r .result.status)" != "active" ]; then
      for id in $(records "$Z" "&proxied=true" | jq -r '.result[].id'); do
        cf PATCH "/zones/$Z/dns_records/$id" '{"proxied":false}' >/dev/null; echo "Set record $id to DNS only"; done
    fi
  fi
  say_ns "$Z"
  ;;
golive)
  Z=$(zone_id); [ -z "$Z" ] && { echo "No zone for $D"; exit 1; }
  ST=$(cf GET "/zones/$Z" | jq -r .result.status)
  [ "$ST" = "active" ] || { echo "Zone is $ST: switch the nameservers at the registrar first, then run golive again"; exit 1; }
  TARGET="$PROJECT.pages.dev"
  for H in "$D" "www.$D"; do
    cf POST "/accounts/$CF_ACCOUNT/pages/projects/$PROJECT/domains" "$(jq -nc --arg n "$H" '{name:$n}')" >/dev/null \
      && echo "Pages custom domain added: $H" || echo "Pages custom domain $H: already there or refused (see above)"
    R=$(records "$Z" "&name=$H" | jq '[.result[]|select(.type=="A" or .type=="AAAA" or .type=="CNAME")]')
    if [ "$(jq --arg t "$TARGET" 'length==1 and .[0].type=="CNAME" and .[0].content==$t' <<<"$R")" = "true" ]; then
      id=$(jq -r '.[0].id' <<<"$R"); cf PATCH "/zones/$Z/dns_records/$id" '{"proxied":true}' >/dev/null
      echo "$H: CNAME to $TARGET (proxied)"
    else
      for id in $(jq -r '.[].id' <<<"$R"); do
        echo "$H: replacing $(jq -r --arg i "$id" '.[]|select(.id==$i)|.type+" "+.content' <<<"$R")"
        cf DELETE "/zones/$Z/dns_records/$id" >/dev/null; done
      cf POST "/zones/$Z/dns_records" "$(jq -nc --arg n "$H" --arg t "$TARGET" '{type:"CNAME",name:$n,content:$t,proxied:true,ttl:1}')" >/dev/null
      echo "$H: CNAME to $TARGET (proxied) created"
    fi
  done
  # One 301 between www and the root: MAIN_WWW=true in site.env keeps www as the main address
  if [ -f "sites/$SITE/site.env" ] && grep -q '^MAIN_WWW=true$' "sites/$SITE/site.env"; then
    FROM="$D"; TO="www.$D"; REF=root_to_www; DESC="Redirect from root to WWW"
  else FROM="www.$D"; TO="$D"; REF=www_to_root; DESC="Redirect from WWW to root"; fi
  RULE=$(jq -nc --arg f "$FROM" --arg t "$TO" --arg r "$REF" --arg n "$DESC" '{ref:$r,description:$n,
    expression:("(http.host eq \""+$f+"\")"),action:"redirect",
    action_parameters:{from_value:{status_code:301,preserve_query_string:true,
      target_url:{expression:("concat(\"https://"+$t+"\", http.request.uri.path)")}}}}')
  if EP=$(cf GET "/zones/$Z/rulesets/phases/http_request_dynamic_redirect/entrypoint" 2>/dev/null); then
    if jq -e --arg r "$REF" --arg e "(http.host eq \"$FROM\")" '.result.rules[]?|select(.ref==$r or .expression==$e)' <<<"$EP" >/dev/null; then
      echo "$FROM redirect rule already there"
    else cf POST "/zones/$Z/rulesets/$(jq -r .result.id <<<"$EP")/rules" "$RULE" >/dev/null; echo "$FROM -> $TO 301 rule added"; fi
  else
    cf PUT "/zones/$Z/rulesets/phases/http_request_dynamic_redirect/entrypoint" "$(jq -nc --argjson r "$RULE" '{rules:[$r]}')" >/dev/null
    echo "$FROM -> $TO 301 rule created"
  fi
  # Cloudflare does not pass cPanel's CalDAV/CardDAV ports, so the apex SRVs must name mail.<domain>
  for s in _caldav._tcp _caldavs._tcp _carddav._tcp _carddavs._tcp; do
    for row in $(records "$Z" "&type=SRV&name=$s.$D" | jq -c '.result[]|{id,data}'); do
      if [ "$(jq -r '.data.target' <<<"$row" | sed 's/\.$//')" = "$D" ]; then
        cf PATCH "/zones/$Z/dns_records/$(jq -r .id <<<"$row")" "$(jq -c --arg m "mail.$D" '{type:"SRV",data:(.data|.target=$m)}' <<<"$row")" >/dev/null
        echo "$s.$D SRV -> mail.$D"
      fi
    done
  done
  NS1=$(cf GET "/zones/$Z" | jq -r '.result.name_servers[0]')
  echo "For the old cPanel zone's @ A (step 10): $(dig +short A "$D" @"$NS1" | tr '\n' ' ')"
  ;;
*) echo "Unknown phase $PHASE"; exit 1 ;;
esac
