#!/usr/bin/env python3
"""Daily money-market & government yield series -> data/stats/rates.json (last ~90 observations each).
Sources (keyless): NY Fed SOFR API, ECB euro short-term rate (EST) SDMX, FRED CSV (US Treasury constant-maturity yields H.15). Never fails the workflow."""
import csv, io, json, sys, urllib.request, datetime as dt
UA = {"User-Agent": "agentwebcensus/1.0 (+https://agents.datacensus.org)"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=45).read().decode()
S = {}
def put(k, name, unit, src, url, obs):
    obs = sorted(obs)[-90:]
    if len(obs) >= 5: S[k] = {"name": name, "unit": unit, "source": src, "source_url": url, "obs": obs}
try:
    j = json.loads(get("https://markets.newyorkfed.org/api/rates/secured/sofr/last/90.json"))
    put("sofr", "SOFR (Secured Overnight Financing Rate)", "%", "Federal Reserve Bank of New York", "https://www.newyorkfed.org/markets/reference-rates/sofr",
        [(r["effectiveDate"], float(r["percentRate"])) for r in j["refRates"]])
except Exception as ex: print("sofr failed:", ex)
try:
    rows = csv.DictReader(io.StringIO(get("https://data-api.ecb.europa.eu/service/data/EST/B.EU000A2X2A25.WT?lastNObservations=90&format=csvdata")))
    put("estr", "Euro short-term rate (€STR)", "%", "European Central Bank", "https://www.ecb.europa.eu/stats/financial_markets_and_interest_rates/euro_short-term_rate/html/index.en.html",
        [(r["TIME_PERIOD"], float(r["OBS_VALUE"])) for r in rows])
except Exception as ex: print("estr failed:", ex)
start = (dt.date.today() - dt.timedelta(days=150)).isoformat()
for k, sid, nm in [("ust3m", "DGS3MO", "3-month"), ("ust2y", "DGS2", "2-year"), ("ust5y", "DGS5", "5-year"), ("ust10y", "DGS10", "10-year"), ("ust30y", "DGS30", "30-year")]:
    try:
        obs = []
        for r in csv.reader(io.StringIO(get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}"))):
            try: obs.append((r[0], float(r[1])))
            except (ValueError, IndexError): pass
        put(k, f"US Treasury {nm} constant-maturity yield", "%", "Board of Governors of the Federal Reserve System (H.15), via FRED", f"https://fred.stlouisfed.org/series/{sid}", obs)
    except Exception as ex: print(k, "failed:", ex)
if len(S) >= 4:
    json.dump({"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "series": S}, open("data/stats/rates.json", "w"), separators=(",", ":"))
    print("rates:", {k: v["obs"][-1] for k, v in S.items()})
else: print("too few series, keeping old file")
