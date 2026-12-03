#!/usr/bin/env python3
"""UK electricity carbon intensity by region (Carbon Intensity API: National Energy System Operator, Environmental Defense Fund Europe, University of Oxford).
Licence: CC BY 4.0 ("Our API is licensed under the CC BY 4.0 license", https://carbonintensity.org.uk/).
3 requests per run: /regional (now, 14 DNO regions + England/Scotland/Wales + GB, generation mix), /regional/intensity/{from}/fw48h (48 h forecast, all regions), /intensity/date (national today).
Output data/stats/carbon_uk.json. Times are UTC. Keeps old file on any failure; never fails."""
import json, sys, os, urllib.request, datetime as dt
UA = {"User-Agent": "agentwebcensus/1.0 (+https://agents.datacensus.org)", "Accept": "application/json"}
API = "https://api.carbonintensity.org.uk"
OUTF = "data/stats/carbon_uk.json"
LIC = "CC BY 4.0 (creativecommons.org/licenses/by/4.0): Carbon Intensity API by National Energy System Operator, Environmental Defense Fund Europe and University of Oxford, without changes"


def get(path):
    return json.loads(urllib.request.urlopen(urllib.request.Request(API + path, headers=UA), timeout=60).read())["data"]


def pt(s): return dt.datetime.strptime(s, "%Y-%m-%dT%H:%MZ").replace(tzinfo=dt.timezone.utc)


def best_window(slots, now_from):
    """slots [(from_str, forecast)] 30-min; lowest-average 3 h (6 slots) window starting within the next 24 h (windows end <= +24 h)."""
    t0 = pt(now_from); best = None
    for i in range(0, len(slots) - 5):
        if pt(slots[i][0]) + dt.timedelta(hours=3) > t0 + dt.timedelta(hours=24): break
        w = slots[i:i + 6]
        if any(pt(w[j][0]) - pt(w[0][0]) != dt.timedelta(minutes=30 * j) for j in range(6)): continue
        a = sum(x[1] for x in w) / 6
        if best is None or a < best[2] - 1e-9: best = (w[0][0], (pt(w[0][0]) + dt.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%MZ"), round(a, 1))
    return {"from": best[0], "to": best[1], "avg": best[2]} if best else None


def main():
    cur = get("/regional")[0]; now_from = cur["from"]
    fw = get(f"/regional/intensity/{now_from}/fw48h")
    nat = get("/intensity/date")
    byreg = {}
    for slot in fw:
        if slot["from"] < now_from: continue  # forecast may start before the current half-hour
        for r in slot["regions"]:
            if r["intensity"].get("forecast") is not None:
                byreg.setdefault(r["regionid"], []).append((slot["from"], r["intensity"]["forecast"], r["intensity"]["index"]))
    regions = {}
    for r in cur["regions"]:
        rid = r["regionid"]; f = byreg.get(rid, [])
        if rid == 18 or not f or r["intensity"].get("forecast") is None: continue  # 18 = GB aggregate, kept as national mix below
        regions[str(rid)] = {"id": rid, "name": r["shortname"], "operator": r["dnoregion"], "intensity": r["intensity"]["forecast"], "index": r["intensity"]["index"],
                             "mix": {m["fuel"]: m["perc"] for m in r["generationmix"]},
                             "fc": [[a, b, c] for a, b, c in f if a.endswith(":00Z")],
                             "best3h": best_window([(a, b) for a, b, _ in f], now_from)}
    gb = next((r for r in cur["regions"] if r["regionid"] == 18), None)
    if len(regions) < 14 or not nat: raise ValueError(f"incomplete: {len(regions)} regions, {len(nat)} national slots")
    return {"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "from": now_from, "unit": "gCO2/kWh", "timezone": "UTC", "licence": LIC,
            "source": "Carbon Intensity API, https://api.carbonintensity.org.uk/ (https://carbonintensity.org.uk/)",
            "gb_mix": {m["fuel"]: m["perc"] for m in gb["generationmix"]} if gb else {},
            "national": [[n["from"], n["intensity"].get("forecast"), n["intensity"].get("actual"), n["intensity"].get("index")] for n in nat],
            "regions": regions}


if __name__ == "__main__":
    try:
        out = main()
    except Exception as ex:  # noqa: BLE001
        print("carbon_uk failed, keeping old file:", ex); sys.exit(0)
    json.dump(out, open(OUTF, "w"), separators=(",", ":"))
    print(f"carbon_uk: {len(out['regions'])} regions, from {out['from']}")
