#!/usr/bin/env python3
"""US extra data -> data/stats/us_extra.json.
A) Freddie Mac PMMS weekly 30y/15y fixed mortgage rates (PMMS page: "Information from this document may be used with proper attribution.")
B) BLS LAUS seasonally adjusted unemployment rate per state + DC (FRED series <ST>UR, public domain) and national UNRATE.
Keyless, ~53 requests, retries with backoff; failed series keep previous values; refuses to overwrite when nothing was fetched."""
import csv, io, json, os, sys, time, urllib.request, datetime as dt
UA = {"User-Agent": "agentwebcensus/1.0 (+https://agents.datacensus.org)"}
OUT = "data/stats/us_extra.json"
STATES = {"AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware",
 "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
 "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
 "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
 "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
 "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
 "WI": "Wisconsin", "WY": "Wyoming"}

def get(u, tries=4):
    for i in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=45).read().decode("utf-8-sig")
        except Exception as ex:
            if i == tries - 1: raise
            time.sleep(2 * 2 ** i)

def main():
    try: old = json.load(open(OUT))
    except Exception: old = {}
    new = {"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "mortgage": old.get("mortgage"), "unemployment": dict(old.get("unemployment", {}))}
    fetched = 0
    try:
        obs = []
        for r in csv.DictReader(io.StringIO(get("https://www.freddiemac.com/pmms/docs/PMMS_history.csv"))):
            try:
                m, d, y = r["date"].strip().split("/")
                obs.append([f"{int(y):04d}-{int(m):02d}-{int(d):02d}", float(r["pmms30"]), float(r["pmms15"]) if r["pmms15"].strip() else None])
            except (ValueError, KeyError): pass
        obs.sort()
        if len(obs) > 60:
            new["mortgage"] = {"source": "Freddie Mac Primary Mortgage Market Survey (PMMS)", "source_url": "https://www.freddiemac.com/pmms",
                               "licence_note": "PMMS page: 'Information from this document may be used with proper attribution.'", "obs": obs[-135:]}
            fetched += 1
    except Exception as ex: print("pmms failed:", ex)
    ids = {"US": "UNRATE", **{k: k + "UR" for k in STATES}}
    start = f"{dt.date.today().year - 5}-01-01"
    for k, sid in ids.items():
        try:
            obs = []
            for r in csv.reader(io.StringIO(get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}"))):
                try: obs.append([r[0][:7], float(r[1])])
                except (ValueError, IndexError): pass
            if len(obs) >= 24:
                new["unemployment"][k] = {"name": "United States" if k == "US" else STATES[k], "series": sid, "obs": obs}; fetched += 1
            else: print(sid, "too short")
        except Exception as ex: print(sid, "failed:", ex)
        time.sleep(0.3)
    if fetched == 0:
        print("nothing fetched, keeping old file"); return 1
    json.dump(new, open(OUT, "w"), separators=(",", ":"))
    print("us_extra: fetched", fetched, "series; mortgage last", (new["mortgage"] or {}).get("obs", [None])[-1])
    return 0

if __name__ == "__main__": sys.exit(main())
