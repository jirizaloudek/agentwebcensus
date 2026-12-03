#!/usr/bin/env python3
"""US drug shortages (FDA Drug Shortage Database via openFDA, CC0 / public domain; keyless API https://api.fda.gov/drug/shortages.json).
Output data/stats/drug_shortages.json grouped by generic drug name. 2-3 requests per run (keyless limit: 240/min, 1000/day).
Refuses to overwrite the old file if the fetch fails or returns < MIN_RECORDS records. Stdlib only."""
import json, os, re, sys, time, urllib.request, urllib.error, datetime as dt
UA = {"User-Agent": "agentwebcensus/1.0 (+https://agents.datacensus.org)"}
API = "https://api.fda.gov/drug/shortages.json"
OUTF = "data/stats/drug_shortages.json"
MIN_RECORDS = 500
RANK = {"Current": 0, "To Be Discontinued": 1, "Resolved": 2}


def get(skip):
    last = None
    for i in range(3):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(f"{API}?limit=1000&skip={skip}", headers=UA), timeout=60))
        except Exception as ex:  # noqa: BLE001
            last = ex
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"openFDA request failed (skip={skip}): {last}")


def iso(d):
    try: return dt.datetime.strptime(d, "%m/%d/%Y").date().isoformat()
    except Exception: return ""  # noqa: BLE001


def norm(s):
    return re.sub(r"\s+", " ", (s or "").strip())


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower().replace("&", "and").replace("'", "")).strip("-")


def main():
    recs, total, meta = [], None, {}
    skip = 0
    while True:
        b = get(skip)
        meta = b.get("meta", {})
        total = meta.get("results", {}).get("total", 0)
        recs += b.get("results", [])
        skip += 1000
        if skip >= total or skip > 25000: break
        time.sleep(1)
    if len(recs) < MIN_RECORDS or len(recs) < total:
        print(f"drug shortages: only {len(recs)} of {total} records, keeping old data"); return 0
    drugs = {}
    for r in recs:
        name = norm(r.get("generic_name"))
        if not name: continue
        key = name.lower()
        D = drugs.setdefault(key, {"names": {}, "cats": set(), "pres": []})
        D["names"][name] = D["names"].get(name, 0) + 1
        D["cats"].update(norm(c) for c in r.get("therapeutic_category", []) if c)
        p = {"presentation": norm(r.get("presentation")), "company": norm(r.get("company_name")), "status": r.get("status") or "",
             "availability": norm(r.get("availability")), "reason": norm(r.get("shortage_reason")),
             "update_date": iso(r.get("update_date")), "initial_posting_date": iso(r.get("initial_posting_date"))}
        for src, dst in (("related_info", "related_info"), ("resolved_note", "resolved_note")):
            if r.get(src): p[dst] = norm(r[src])
        if r.get("discontinued_date"): p["discontinued_date"] = iso(r["discontinued_date"]) or norm(r["discontinued_date"])
        if r.get("dosage_form"): p["dosage_form"] = norm(r["dosage_form"])
        D["pres"].append(p)
    out, used = {}, set()
    for key in sorted(drugs):
        D = drugs[key]
        slug = slugify(key) or "drug"
        while slug in used: slug += "-x"
        used.add(slug)
        pres = sorted(D["pres"], key=lambda p: (RANK.get(p["status"], 9), p["presentation"], p["company"]))
        sts = {p["status"] for p in pres}
        overall = "Current" if "Current" in sts else "To Be Discontinued" if "To Be Discontinued" in sts else "Resolved"
        out[slug] = {"name": sorted(D["names"].items(), key=lambda kv: (-kv[1], kv[0]))[0][0], "status": overall,
                     "categories": sorted(D["cats"]), "latest_update": max((p["update_date"] for p in pres), default=""), "presentations": pres}
    json.dump({"fetched": dt.datetime.now(dt.timezone.utc).date().isoformat(), "source_last_updated": meta.get("last_updated", ""), "records": len(recs),
               "source": "FDA Drug Shortage Database via openFDA (https://api.fda.gov/drug/shortages.json); original: https://dps.fda.gov/drugshortages",
               "licence": "CC0 1.0 / public domain (https://open.fda.gov/license/)", "drugs": out},
              open(OUTF, "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"drug shortages: {len(recs)} records, {len(out)} drugs")
    return 0


if __name__ == "__main__":
    try: sys.exit(main())
    except Exception as ex:  # noqa: BLE001
        print("drug shortages failed:", ex); sys.exit(0)
