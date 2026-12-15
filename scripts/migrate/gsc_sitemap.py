#!/usr/bin/env python3
"""
Submits https://<domain>/sitemap_index.xml to Google Search Console with a service account.
Env: GSC_SERVICE_ACCOUNT_JSON (the service account's JSON key). Needs google-auth and requests.
Usage: gsc_sitemap.py <domain> [sitemap path, default /sitemap_index.xml]
Only the sitemap submit: it reads which properties the account can see, picks this domain's
(domain property first, then https://<domain>/), submits, and reads the sitemap's status back.
"""
import json
import os
import sys
from urllib.parse import quote

from google.oauth2 import service_account
from google.auth.transport.requests import AuthorizedSession

D = sys.argv[1].lower().rstrip(".")
path = sys.argv[2] if len(sys.argv) > 2 else "/sitemap_index.xml"
API = "https://www.googleapis.com/webmasters/v3"
info = json.loads(os.environ["GSC_SERVICE_ACCOUNT_JSON"])
creds = service_account.Credentials.from_service_account_info(
    info, scopes=["https://www.googleapis.com/auth/webmasters"])
s = AuthorizedSession(creds)
print(f"Service account: {info.get('client_email')}")

r = s.get(f"{API}/sites")
r.raise_for_status()
sites = {e["siteUrl"]: e.get("permissionLevel") for e in r.json().get("siteEntry", [])}
prop = next((p for p in (f"sc-domain:{D}", f"https://{D}/", f"https://www.{D}/") if p in sites), None)
if not prop:
    sys.exit(f"The service account can't see a Search Console property for {D}. "
             f"Add it as a user (Full) on the property. It sees: {sorted(sites) or 'nothing'}")
if sites[prop] not in ("siteOwner", "siteFullUser"):
    sys.exit(f"{prop}: the service account is '{sites[prop]}'; submitting needs Full or Owner")

feed = f"https://{D}{path}"
r = s.put(f"{API}/sites/{quote(prop, safe='')}/sitemaps/{quote(feed, safe='')}")
if r.status_code >= 300:
    sys.exit(f"Submit failed: HTTP {r.status_code} {r.text[:300]}")
print(f"Submitted {feed} to {prop}")
r = s.get(f"{API}/sites/{quote(prop, safe='')}/sitemaps/{quote(feed, safe='')}")
if r.ok:
    m = r.json()
    print(f"  last submitted {m.get('lastSubmitted')}, pending {m.get('isPending')}, "
          f"errors {m.get('errors')}, warnings {m.get('warnings')}")
