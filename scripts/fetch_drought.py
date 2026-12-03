#!/usr/bin/env python3
"""U.S. Drought Monitor, county + state drought statistics (NDMC/UNL, USDA, NOAA, NASA; free for third parties with credit).
Endpoint: usdmdataservices.unl.edu (keyless). CountyStatistics takes a comma list of two-letter state codes in `aoi`; StateStatistics takes comma list of
state FIPS codes (it does NOT accept letters). statisticsType=1 = CUMULATIVE percent of area (D1 = D1 or worse). Weekly maps are dated Tuesday.
Output data/stats/drought.json (compact): last WEEKS maps for every county and state. Stdlib only.
Exits non-zero WITHOUT overwriting the previous file if a request fails or < MINCOUNTIES counties are returned."""
import json, sys, os, time, urllib.request, datetime as dt
API = "https://usdmdataservices.unl.edu/api"
UA = {"User-Agent": "AgentWebCensusBot/0.1 (+https://agents.datacensus.org/about/)", "Accept": "application/json"}
OUTF = "data/stats/drought.json"
WEEKS, MINCOUNTIES, GROUP = 13, 3000, 5
STATES = {"AL": ("Alabama", "01"), "AK": ("Alaska", "02"), "AZ": ("Arizona", "04"), "AR": ("Arkansas", "05"), "CA": ("California", "06"), "CO": ("Colorado", "08"),
          "CT": ("Connecticut", "09"), "DE": ("Delaware", "10"), "DC": ("District of Columbia", "11"), "FL": ("Florida", "12"), "GA": ("Georgia", "13"), "HI": ("Hawaii", "15"),
          "ID": ("Idaho", "16"), "IL": ("Illinois", "17"), "IN": ("Indiana", "18"), "IA": ("Iowa", "19"), "KS": ("Kansas", "20"), "KY": ("Kentucky", "21"),
          "LA": ("Louisiana", "22"), "ME": ("Maine", "23"), "MD": ("Maryland", "24"), "MA": ("Massachusetts", "25"), "MI": ("Michigan", "26"), "MN": ("Minnesota", "27"),
          "MS": ("Mississippi", "28"), "MO": ("Missouri", "29"), "MT": ("Montana", "30"), "NE": ("Nebraska", "31"), "NV": ("Nevada", "32"), "NH": ("New Hampshire", "33"),
          "NJ": ("New Jersey", "34"), "NM": ("New Mexico", "35"), "NY": ("New York", "36"), "NC": ("North Carolina", "37"), "ND": ("North Dakota", "38"), "OH": ("Ohio", "39"),
          "OK": ("Oklahoma", "40"), "OR": ("Oregon", "41"), "PA": ("Pennsylvania", "42"), "RI": ("Rhode Island", "44"), "SC": ("South Carolina", "45"), "SD": ("South Dakota", "46"),
          "TN": ("Tennessee", "47"), "TX": ("Texas", "48"), "UT": ("Utah", "49"), "VT": ("Vermont", "50"), "VA": ("Virginia", "51"), "WA": ("Washington", "53"),
          "WV": ("West Virginia", "54"), "WI": ("Wisconsin", "55"), "WY": ("Wyoming", "56"), "PR": ("Puerto Rico", "72")}
NREQ = 0


def get(kind, aoi, start, end, tries=4):
    global NREQ
    url = f"{API}/{kind}/GetDroughtSeverityStatisticsByAreaPercent?aoi={aoi}&startdate={start}&enddate={end}&statisticsType=1"
    last = None
    for i in range(tries):
        NREQ += 1
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
            d = json.loads(b)
            if isinstance(d, list) and d: return d
            last = ValueError("empty response")
        except Exception as ex:  # noqa: BLE001
            last = ex
        time.sleep(3 * (i + 1))
    raise last


def row(x): return [round(x[k], 2) for k in ("d0", "d1", "d2", "d3", "d4")]


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    f = lambda d: f"{d.month}/{d.day}/{d.year}"
    start, end = f(today - dt.timedelta(days=7 * WEEKS + 9)), f(today)
    codes = sorted(STATES)
    try:
        cr = []
        for i in range(0, len(codes), GROUP):
            cr += get("CountyStatistics", ",".join(codes[i:i + GROUP]), start, end); time.sleep(1)
        sr = get("StateStatistics", ",".join(STATES[c][1] for c in codes), start, end)
    except Exception as ex:  # noqa: BLE001
        print("drought: fetch failed:", ex); sys.exit(1)
    dates = sorted({x["mapDate"][:10] for x in cr}, reverse=True)[:WEEKS]
    ix = {d: i for i, d in enumerate(dates)}
    counties = {}
    for x in cr:
        d = x["mapDate"][:10]
        if d not in ix or x["state"] not in STATES: continue
        c = counties.setdefault(x["fips"], {"n": x["county"].strip(), "s": x["state"], "w": [None] * len(dates)})
        c["w"][ix[d]] = row(x)
    # keep only counties that have the latest week; fill gaps with None (rendered as a dash)
    counties = {k: v for k, v in counties.items() if v["w"][0] is not None}
    states = {}
    for x in sr:
        d = x["mapDate"][:10]
        if d not in ix: continue
        st = states.setdefault(x["stateAbbreviation"], {"w": [None] * len(dates)})
        st["w"][ix[d]] = row(x)
    states = {k: {"name": STATES[k][0], "fips": STATES[k][1], "w": v["w"]} for k, v in sorted(states.items()) if k in STATES and v["w"][0] is not None}
    if len(counties) < MINCOUNTIES or len(states) < 50:
        print("drought: only", len(counties), "counties,", len(states), "states; keeping old file"); sys.exit(1)
    out = {"generated": today.isoformat(), "dates": dates, "source": "U.S. Drought Monitor (National Drought Mitigation Center, University of Nebraska-Lincoln)",
           "source_url": "https://droughtmonitor.unl.edu/", "data_url": "https://droughtmonitor.unl.edu/DmData/DataDownload/WebServiceInfo.aspx",
           "licence": "Free to use by third parties with credit (droughtmonitor.unl.edu/About/Permission.aspx)", "licence_url": "https://droughtmonitor.unl.edu/About/Permission.aspx",
           "attribution": "The U.S. Drought Monitor is jointly produced by the National Drought Mitigation Center at the University of Nebraska-Lincoln, the U.S. Department of Agriculture, the National Oceanic and Atmospheric Administration and NASA. Data courtesy of NDMC, via https://droughtmonitor.unl.edu.",
           "cumulative": True, "columns": ["D0", "D1", "D2", "D3", "D4"], "unit": "percent of area (cumulative: D1 = D1 or worse)",
           "counties": dict(sorted(counties.items())), "states": states}
    tmp = OUTF + ".tmp"
    json.dump(out, open(tmp, "w"), separators=(",", ":"), ensure_ascii=False)
    if os.path.getsize(tmp) > 10_000_000: print("drought: json too large"); sys.exit(1)
    os.replace(tmp, OUTF)
    print("drought:", len(counties), "counties,", len(states), "states, weeks", dates[0], "..", dates[-1], ",", NREQ, "requests,", os.path.getsize(OUTF), "bytes")


main()
