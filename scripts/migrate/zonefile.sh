#!/usr/bin/env bash
# Read-only. BIND zone file (name, TTL, IN, type, data) from <ns>'s answers for every
# hostname in <names_file>, all record types. Same logic as dns-zonefile.yml.
# Usage: zonefile.sh <names_file> <ns>
set -uo pipefail
NAMES="$1"; NS="$2"
while read -r n; do
  case "$n" in ''|\#*) continue;; esac
  for t in A AAAA CNAME MX TXT SRV CAA; do
    dig +noall +answer +norec +nocrypto "$n" $t @"$NS" 2>/dev/null | awk -v n="$n." -v t="$t" '$1==n && $4==t'
  done
done < "$NAMES" | awk 'BEGIN{OFS="\t"} {d=$5; for(i=6;i<=NF;i++) d=d" "$i; print $1,$2,$3,$4,d}' | sort -u
