#!/usr/bin/env python3
"""US FDA drug and food recalls (enforcement reports via openFDA, CC0 / public domain; keyless API https://api.fda.gov/{drug,food}/enforcement.json).
Output data/stats/fda_recalls.json: recalls with report_date in the last 24 months. A few requests per run (limit 40; keyless limit: 240/min, 1000/day).
Refuses to overwrite the old file if the fetch fails or returns < MIN_RECORDS records. Stdlib only."""
import json, re, sys, time, urllib.request, urllib.error, datetime as dt
UA = {"User-Agent": "agentwebcensus/1.0 (+https://agents.datacensus.org)"}
API = "https://api.fda.gov/%s/enforcement.json"
OUTF = "data/stats/fda_recalls.json"
MIN_RECORDS = 1000
MAX_REQ = 40
REQ = [0]


def get(kind, search, skip):
    if REQ[0] >= MAX_REQ: raise RuntimeError("request budget exhausted")
    last = None
    for i in range(3):
        REQ[0] += 1
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(f"{API % kind}?search={search}&limit=1000&skip={skip}", headers=UA), timeout=60))
        except urllib.error.HTTPError as ex:
            if ex.code == 404: return {"meta": {"results": {"total": 0}}, "results": []}  # openFDA: 404 = no match
            last = ex
        except Exception as ex:  # noqa: BLE001
            last = ex
        time.sleep(3 * (i + 1))
    raise RuntimeError(f"openFDA request failed ({kind}, skip={skip}): {last}")


def norm(s):
    return re.sub(r"\s+", " ", (s or "").strip())


def iso(d):
    d = (d or "").strip()
    return f"{d[:4]}-{d[4:6]}-{d[6:8]}" if re.fullmatch(r"\d{8}", d) else ""


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    start = today.replace(year=today.year - 2, day=1) if today.month != 2 or today.day != 29 else today.replace(year=today.year - 2, day=28)
    search = f"report_date:[{start:%Y%m%d}+TO+{today:%Y%m%d}]"
    recs, meta = {}, {}
    for kind, typ in (("drug", "Drug"), ("food", "Food")):
        skip, got, total = 0, 0, 0
        while True:
            b = get(kind, search, skip)
            meta[kind] = b.get("meta", {}).get("last_updated", "")
            total = b.get("meta", {}).get("results", {}).get("total", 0)
            for r in b.get("results", []):
                n = norm(r.get("recall_number"))
                if not n or not iso(r.get("report_date")): continue
                of = r.get("openfda") or {}
                x = {"t": typ, "st": norm(r.get("status")), "cl": norm(r.get("classification")), "pd": norm(r.get("product_description"))[:600],
                     "rs": norm(r.get("reason_for_recall"))[:400], "f": norm(r.get("recalling_firm")), "ci": norm(r.get("city")), "s": norm(r.get("state")),
                     "co": norm(r.get("country")), "dp": norm(r.get("distribution_pattern"))[:300], "id": iso(r.get("recall_initiation_date")),
                     "rd": iso(r.get("report_date")), "td": iso(r.get("termination_date")), "vm": norm(r.get("voluntary_mandated")),
                     "q": norm(r.get("product_quantity"))[:100], "cd": norm(r.get("code_info"))[:200]}
                if of.get("brand_name"): x["bn"] = ", ".join(of["brand_name"])[:150]
                if of.get("generic_name"): x["gn"] = ", ".join(of["generic_name"])[:150]
                recs[n] = {k: v for k, v in x.items() if v}
            got += len(b.get("results", []))
            skip += 1000
            if skip >= total or skip > 25000 or not b.get("results"): break
            time.sleep(1)
        if got < total:
            print(f"fda recalls: {kind} only {got} of {total}, keeping old data"); return 0
    if len(recs) < MIN_RECORDS:
        print(f"fda recalls: only {len(recs)} records, keeping old data"); return 0
    json.dump({"fetched": today.isoformat(), "from": start.isoformat(), "source_last_updated": max(meta.values()), "records": len(recs),
               "source": "FDA enforcement reports via openFDA (https://api.fda.gov/drug/enforcement.json, /food/enforcement.json); original: https://www.accessdata.fda.gov/scripts/ires/index.cfm",
               "licence": "CC0 1.0 / public domain (https://open.fda.gov/license/)",
               "note": "keys: t type, st status, cl classification, pd product description, rs reason, f firm, ci city, s state, co country, dp distribution, id initiation date, rd report date, td termination date, vm voluntary/mandated, q quantity, cd code info (truncated), bn brand, gn generic",
               "recalls": {k: recs[k] for k in sorted(recs)}}, open(OUTF, "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"fda recalls: {len(recs)} records, {REQ[0]} requests")
    return 0


if __name__ == "__main__":
    try: sys.exit(main())
    except Exception as ex:  # noqa: BLE001
        print("fda recalls failed:", ex); sys.exit(0)
