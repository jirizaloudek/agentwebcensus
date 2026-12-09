#!/usr/bin/env python3
"""US CPSC consumer product recalls (public API https://www.saferproducts.gov/RestWebServices/Recall, US government work).
Output data/stats/cpsc_recalls.json: recalls dated in the last 5 years. One request per run. Keeps the old file when the fetch fails or returns < MIN_RECORDS. Stdlib only."""
import json, re, sys, time, urllib.request, datetime as dt
UA = {"User-Agent": "agentwebcensus/1.0 (+https://agents.datacensus.org)"}
OUTF = "data/stats/cpsc_recalls.json"
MIN_RECORDS = 1000


def norm(s, n=600):
    return re.sub(r"\s+", " ", (s or "").strip())[:n]


def names(lst, key="Name", n=300):
    return norm("; ".join(norm(x.get(key, ""), n) for x in (lst or []) if x.get(key)), n)


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    start = today.replace(year=today.year - 5, day=1) if not (today.month == 2 and today.day == 29) else today.replace(year=today.year - 5, day=28)
    url = f"https://www.saferproducts.gov/RestWebServices/Recall?format=json&RecallDateStart={start.isoformat()}"
    data, last = None, None
    for i in range(3):
        try:
            data = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90)); break
        except Exception as ex:  # noqa: BLE001
            last = ex; time.sleep(5 * (i + 1))
    if data is None: raise RuntimeError(f"CPSC fetch failed: {last}")
    recs = {}
    for r in data:
        n = norm(r.get("RecallNumber"), 20); d = (r.get("RecallDate") or "")[:10]
        if not n or not d or not r.get("Title"): continue
        p = (r.get("Products") or [{}])[0]
        x = {"ti": norm(r["Title"], 250), "d": d, "u": norm(r.get("URL"), 300), "pn": norm(p.get("Name"), 200), "pd": norm(r.get("Description"), 700),
             "un": norm(p.get("NumberOfUnits"), 80), "hz": names(r.get("Hazards"), n=400), "rm": names(r.get("Remedies"), n=500),
             "ro": ", ".join(o.get("Option", "") for o in (r.get("RemedyOptions") or []) if o.get("Option")), "inj": names(r.get("Injuries"), n=300),
             "sa": names(r.get("Retailers"), n=300), "mf": names(r.get("Manufacturers"), n=150) or names(r.get("Importers"), n=150),
             "co": ", ".join(c.get("Country", "") for c in (r.get("ManufacturerCountries") or []) if c.get("Country")),
             "ct": norm(r.get("ConsumerContact"), 300)}
        recs[n] = {k: v for k, v in x.items() if v}
    if len(recs) < MIN_RECORDS:
        print(f"cpsc recalls: only {len(recs)} records, keeping old data"); return 0
    json.dump({"fetched": today.isoformat(), "from": start.isoformat(), "records": len(recs),
               "source": "US Consumer Product Safety Commission, Recalls API (https://www.saferproducts.gov/RestWebServices/Recall); original notices: https://www.cpsc.gov/Recalls",
               "licence": "US federal government work, public domain (CPSC data policy: https://www.cpsc.gov/Recalls/CPSC-Recalls-Application-Program-Interface-API-Information)",
               "note": "keys: ti title, d recall date, u CPSC URL, pn product, pd description, un units, hz hazard, rm remedy, ro remedy options, inj injuries, sa sold at, mf manufacturer/importer, co manufacturer country, ct consumer contact",
               "recalls": {k: recs[k] for k in sorted(recs)}}, open(OUTF, "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"cpsc recalls: {len(recs)} records")
    return 0


if __name__ == "__main__":
    try: sys.exit(main())
    except Exception as ex:  # noqa: BLE001
        print("cpsc recalls failed:", ex); sys.exit(0)
