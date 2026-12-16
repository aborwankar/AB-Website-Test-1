#!/usr/bin/env python3
"""Print a short summary of a Lighthouse JSON report: scores, key metrics, and every
audit that isn't passing, with up to 6 of its items (element snippet or URL, and savings)."""
import json
import sys

rep = json.load(open(sys.argv[1]))
label = sys.argv[2] if len(sys.argv) > 2 else ""
LIMIT = 15
print(f"===== Lighthouse {label}: {rep.get('finalDisplayedUrl') or rep.get('finalUrl')} =====")
cats = rep["categories"]
print("Scores: " + ", ".join(f"{c['title']} {round((c['score'] or 0) * 100)}" for c in cats.values()))
A = rep["audits"]
for k in ("first-contentful-paint", "largest-contentful-paint", "total-blocking-time",
          "cumulative-layout-shift", "speed-index"):
    if k in A:
        print(f"  {A[k]['title']}: {A[k].get('displayValue', '')}")
if "largest-contentful-paint-element" in A:
    for it in (A["largest-contentful-paint-element"].get("details") or {}).get("items", [])[:1]:
        for sub in it.get("items", [it])[:1]:
            n = sub.get("node") or {}
            if n:
                print(f"  LCP element: {n.get('snippet', '')[:200]}")

seen = set()
for cid, c in cats.items():
    for ref in c["auditRefs"]:
        a = A.get(ref["id"])
        if not a or a["id"] in seen:
            continue
        seen.add(a["id"])
        mode = a.get("scoreDisplayMode")
        if mode in ("notApplicable", "manual", "informative") or a.get("score") is None:
            continue
        if a["score"] >= 0.9 and mode != "metricSavings":
            continue
        if mode == "metricSavings" and a["score"] >= 0.9:
            continue
        print(f"\n[{cid}] {a['id']}: {a['title']} (score {a['score']}) {a.get('displayValue', '')}")
        items = (a.get("details") or {}).get("items", [])
        for it in items[:LIMIT]:
            n = it.get("node") or {}
            parts = []
            if n:
                parts.append(n.get("snippet", "")[:180])
                if n.get("explanation"):
                    parts.append(n["explanation"].replace("\n", " ")[:260])
                if n.get("selector"):
                    parts.append("sel=" + n["selector"][:120])
            for f in ("url", "source", "label"):
                v = it.get(f)
                if isinstance(v, str):
                    parts.append(v[:140])
                elif isinstance(v, dict) and v.get("url"):
                    parts.append(v["url"][:140])
            for f in ("wastedBytes", "wastedMs", "totalBytes", "cacheLifetimeMs"):
                if isinstance(it.get(f), (int, float)) and it[f]:
                    parts.append(f"{f}={int(it[f])}")
            if not any(parts):
                parts = [json.dumps({k: v for k, v in it.items() if isinstance(v, (str, int, float))})[:200]]
            print("   - " + " | ".join(p for p in parts if p))
        if len(items) > LIMIT:
            print(f"   ... and {len(items) - LIMIT} more")
