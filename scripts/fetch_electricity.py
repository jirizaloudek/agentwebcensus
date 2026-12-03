#!/usr/bin/env python3
"""Day-ahead wholesale electricity prices by European bidding zone, from Energy-Charts (Fraunhofer ISE) API.
Only zones whose API docs state CC BY 4.0 (Bundesnetzagentur | SMARD.de) are fetched; others are "private use only" and are skipped.
Output data/stats/electricity.json {generated, source, zones:{bzn:{name,country,iso2,slug,licence,days:{date:{start,h:[hourly EUR/MWh]}}}}}.
Days are CET/CEST (Europe/Berlin rules) calendar days; 15-minute prices are averaged to hourly. Keeps old file if < 3 zones succeed; never fails."""
import json, sys, os, time, urllib.request, datetime as dt
UA = {"User-Agent": "agentwebcensus/1.0 (+https://agents.datacensus.org)"}
OUTF = "data/stats/electricity.json"
KEEP = 31
LIC = "CC BY 4.0 (creativecommons.org/licenses/by/4.0) from Bundesnetzagentur | SMARD.de, published via Energy-Charts (Fraunhofer ISE), without changes"
# bzn: (name, country, iso2, slug). DE-AT-LU (historic zone, ended 2018) deliberately excluded.
ZONES = {
    "DE-LU": ("Germany, Luxembourg", "Germany", "DE", "germany-luxembourg"), "AT": ("Austria", "Austria", "AT", "austria"),
    "BE": ("Belgium", "Belgium", "BE", "belgium"), "CH": ("Switzerland", "Switzerland", "CH", "switzerland"),
    "CZ": ("Czech Republic", "Czech Republic", "CZ", "czech-republic"), "DK1": ("Denmark 1", "Denmark", "DK", "denmark-1"),
    "DK2": ("Denmark 2", "Denmark", "DK", "denmark-2"), "FR": ("France", "France", "FR", "france"), "HU": ("Hungary", "Hungary", "HU", "hungary"),
    "IT-North": ("Italy North", "Italy", "IT", "italy-north"), "NL": ("Netherlands", "Netherlands", "NL", "netherlands"),
    "NO2": ("Norway 2", "Norway", "NO", "norway-2"), "PL": ("Poland", "Poland", "PL", "poland"), "SE4": ("Sweden 4", "Sweden", "SE", "sweden-4"),
    "SI": ("Slovenia", "Slovenia", "SI", "slovenia"),
}


def _last_sunday(y, m):
    d = dt.date(y, m, 31)
    return d - dt.timedelta(days=(d.weekday() + 1) % 7)


def offset(ts):
    """UTC offset in hours (1 or 2) of CET/CEST at unix time ts."""
    u = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
    a = dt.datetime.combine(_last_sunday(u.year, 3), dt.time(1), dt.timezone.utc)
    b = dt.datetime.combine(_last_sunday(u.year, 10), dt.time(1), dt.timezone.utc)
    return 2 if a <= u < b else 1


def fetch(bzn, start, end):
    url = f"https://api.energy-charts.info/price?bzn={bzn}&start={start}&end={end}"
    for attempt in range(4):  # the API rate-limits bursts (HTTP 429): back off and retry
        try:
            d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()); break
        except urllib.error.HTTPError as ex:
            if ex.code != 429 or attempt == 3: raise
            time.sleep(15 * (attempt + 1))
    if d.get("unit") != "EUR / MWh": raise ValueError("unexpected unit " + str(d.get("unit")))
    if "CC BY 4.0" not in (d.get("license_info") or ""): raise ValueError("licence not CC BY 4.0: " + str(d.get("license_info")))
    hours = {}  # unix hour start -> [values]
    for t, p in zip(d["unix_seconds"], d["price"]):
        if p is not None: hours.setdefault(t - t % 3600, []).append(p)
    days = {}
    for h in sorted(hours):
        v = sum(hours[h]) / len(hours[h])
        ld = (dt.datetime.fromtimestamp(h, dt.timezone.utc) + dt.timedelta(hours=offset(h))).date().isoformat()
        x = days.setdefault(ld, {"start": h, "h": []})
        x["h"].append(round(v, 2))
    return {k: v for k, v in days.items() if len(v["h"]) >= 23}  # drop partial days


if __name__ == "__main__":
    try:
        old = json.load(open(OUTF)) if os.path.exists(OUTF) else {}
    except Exception:  # noqa: BLE001
        old = {}
    today = dt.datetime.now(dt.timezone.utc).date()
    start, end = (today - dt.timedelta(days=KEEP)).isoformat(), (today + dt.timedelta(days=2)).isoformat()
    out, ok = {}, 0
    for bzn, (name, country, iso2, slug) in ZONES.items():
        try:
            days = fetch(bzn, start, end)
            if not days: raise ValueError("no data")
            keys = sorted(days)[-KEEP:]
            ok += 1
            out[bzn] = {"name": name, "country": country, "iso2": iso2, "slug": slug, "licence": LIC, "days": {k: days[k] for k in keys}}
            print(f"electricity {bzn}: {len(keys)} days, latest {keys[-1]}")
        except Exception as ex:  # noqa: BLE001
            print(f"electricity {bzn} failed:", ex)
            if bzn in old.get("zones", {}): out[bzn] = old["zones"][bzn]
        time.sleep(4)
    if ok < 3:
        print("electricity: too few zones, keeping old file"); sys.exit(0)
    json.dump({"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "unit": "EUR/MWh", "timezone": "CET/CEST (Europe/Berlin)",
               "source": "Energy-Charts (Fraunhofer ISE) day-ahead prices, https://api.energy-charts.info/", "zones": out}, open(OUTF, "w"), separators=(",", ":"))
