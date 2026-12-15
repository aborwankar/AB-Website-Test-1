#!/usr/bin/env bash
# Read-only. Lists every hostname of <domain> that the nameserver <ns> answers for,
# from the standard cPanel names (same lists as dns-report.yml) for the apex and wp.
# Usage: probe_names.sh <domain> <ns>
set -uo pipefail
D="$1"; NS="$2"
NAMES="@ www mail webmail cpanel whm webdisk cpcalendars cpcontacts autodiscover autoconfig ftp smtp imap pop pop3 wp default._domainkey _dmarc _domainconnect _mta-sts _smtp._tls _acme-challenge _cpanel-dcv-test-record"
SRV="_autodiscover._tcp _caldav._tcp _caldavs._tcp _carddav._tcp _carddavs._tcp _imap._tcp _imaps._tcp _pop3._tcp _pop3s._tcp _submission._tcp _submissions._tcp"
WP="www cpanel cpcalendars cpcontacts whm webdisk webmail autodiscover autoconfig default._domainkey _autodiscover._tcp _caldav._tcp _caldavs._tcp _carddav._tcp _carddavs._tcp"
has() { for t in A AAAA CNAME MX TXT SRV CAA; do [ -n "$(dig +short +norec "$1" "$t" @"$NS" 2>/dev/null)" ] && return 0; done; return 1; }
if has "zz-probe-$RANDOM.$D"; then echo "WARNING: wildcard record in $D; every name answers" >&2; echo "*.$D"; fi
{
  for n in $NAMES $SRV; do [ "$n" = "@" ] && echo "$D" || echo "$n.$D"; done
  for n in $WP; do echo "$n.wp.$D"; done
} | while read -r fq; do if has "$fq"; then echo "$fq"; fi; done
# (an "if", not "has && echo": a missing last name must not become the script's exit code)
exit 0
