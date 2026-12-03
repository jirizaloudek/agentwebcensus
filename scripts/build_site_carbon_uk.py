"""/stats/carbon-intensity/uk/: carbon intensity of UK grid electricity by region (data/stats/carbon_uk.json, scripts/fetch_carbon_uk.py).
National page + one page per region (+ .md twins, JSON)."""
import json, os, datetime as dt
from sitelib import *
import build_site_stats as bs

NOTE = ("Carbon intensity = grams of CO2 emitted per kWh of electricity generated and consumed in the region (forecast values from the Carbon Intensity API; regional figures include "
        "imports between regions). Times are UTC (GMT in winter, one hour behind UK clock time in summer). Forecasts change as weather and demand forecasts are updated.")
BASE = "/stats/carbon-intensity/uk/"


def ts(s): return dt.datetime.strptime(s, "%Y-%m-%dT%H:%MZ")
def hm(s): return s[11:16]
def day(s): return s[:10]
def g(v): return f"{v:.0f}"


def build(upd, day_):
    D = json.load(open("data/stats/carbon_uk.json")); R = D["regions"]
    os.makedirs(OUT + "/data", exist_ok=True)
    json.dump(D, open(OUT + "/data/stats-carbon-uk.json", "w"), separators=(",", ":"))
    now = D["from"]
    src = f"Source: {D['source']}; {D['licence']}."
    irow, imd, n = [], [], 0
    order = sorted(R.values(), key=lambda r: (r["intensity"], r["name"]))
    for r in order:
        slug = bs.slugify(r["name"]); url = f"{BASE}{slug}/"; r["slug"] = slug
        fc = r["fc"][:24]; b = r["best3h"]
        win = ""
        if b:
            win = f"; the greenest 3-hour window in the next 24 h is {hm(b['from'])}–{hm(b['to'])} UTC" + ("" if day(b["from"]) == day(now) else f" on {day(b['from'])}") + f" (forecast average {g(b['avg'])} g)"
        first = (f"At {hm(now)} UTC on {day(now)} the grid electricity in {r['name']} had a carbon intensity of {g(r['intensity'])} gCO2/kWh ({r['index']}){win}. "
                 f"Distribution network operator: {r['operator']}." if r["id"] <= 14 else
                 f"At {hm(now)} UTC on {day(now)} the grid electricity in {r['name']} had a carbon intensity of {g(r['intensity'])} gCO2/kWh ({r['index']}){win}.")
        mix = sorted(r["mix"].items(), key=lambda kv: -kv[1])
        mrows = [[k, f"{v:.1f}%"] for k, v in mix if v > 0] or [[mix[0][0], "0.0%"]]
        top = mix[0]
        facts = [f"Generation mix in {r['name']} right now: {', '.join(f'{k} {v:.1f}%' for k, v in mix if v >= 0.5)}.",
                 f"Lowest forecast hour in the next 24 h: {min(fc, key=lambda x: x[1])[1]} gCO2/kWh at {hm(min(fc, key=lambda x: x[1])[0])} UTC; highest: {max(fc, key=lambda x: x[1])[1]} gCO2/kWh at {hm(max(fc, key=lambda x: x[1])[0])} UTC."]
        frows = [[f"{day(a)} {hm(a)}", g(v), ix] for a, v, ix in fc]
        h1 = f"Carbon intensity of electricity in {r['name']} now"
        ch = bs.chart([(hm(a), v) for a, v, _ in fc], f"{r['name']} forecast carbon intensity, next 24 hours (UTC)", " gCO2/kWh")
        body = (f"<h1>{e(h1)}</h1><p>{e(first)}</p><ul class=\"facts\">" + "".join(f"<li>{e(f)}</li>" for f in facts) + "</ul>" + ch +
                "<h2>Generation mix</h2>" + table(["Fuel", "Share"], mrows, num_cols=(1,)) +
                "<h2>Forecast, next 24 hours (hourly, UTC)</h2>" + table(["Hour (UTC)", "gCO2/kWh", "Index"], frows, num_cols=(1,)) +
                f'<p><a href="{BASE}">All UK regions</a> · <a href="/stats/electricity/">Day-ahead electricity prices (Europe)</a> · <a href="{url}index.md">Markdown</a> · '
                f'<a href="/data/stats-carbon-uk.json">JSON</a> · {e(src)} {e(NOTE)}</p>')
        page(url, f"Carbon intensity of electricity in {r['name']} now: {g(r['intensity'])} gCO2/kWh ({r['index']})", first[:300], body, upd)
        bs.write_text(url + "index.md", bs.md_doc(h1, first, [f"- {f}" for f in facts] + ["", "## Generation mix", "| Fuel | Share |", "|---|---|"] + [f"| {a} | {b_} |" for a, b_ in mrows] +
                      ["", "## Forecast, next 24 hours (hourly, UTC)", "| Hour (UTC) | gCO2/kWh | Index |", "|---|---|---|"] + [f"| {a} | {b_} | {c} |" for a, b_, c in frows],
                      BASE_URL + url, upd, upstream="Carbon Intensity API (NESO, EDF Europe, University of Oxford): CC BY 4.0") + f"\n{src} {NOTE}\n")
        bt = f"{hm(b['from'])}–{hm(b['to'])} ({g(b['avg'])})" if b else "–"
        irow.append([f'<a href="{url}">{e(r["name"])}</a>', g(r["intensity"]), r["index"], top[0] + f" {top[1]:.0f}%", bt])
        imd.append(f"| [{r['name']}]({BASE_URL}{url}) | {g(r['intensity'])} | {r['index']} | {top[0]} {top[1]:.0f}% | {bt} |")
        n += 1
    nat = D["national"]
    cur = next((x for x in nat if x[0] == now), nat[-1])
    gm = sorted(D.get("gb_mix", {}).items(), key=lambda kv: -kv[1])
    low = min(order, key=lambda r: r["intensity"]); high = max(order, key=lambda r: r["intensity"])
    intro = (f"At {hm(now)} UTC on {day(now)} the carbon intensity of grid electricity in Great Britain was {cur[1]} gCO2/kWh ({cur[3]}) nationally"
             f"; by region it ranged from {g(low['intensity'])} g in {low['name']} to {g(high['intensity'])} g in {high['name']}. "
             f"The table lists the 17 regions (14 distribution network regions plus England, Scotland and Wales) with the greenest 3-hour window in the next 24 h. Refreshed daily; the data is a half-hourly forecast from the Carbon Intensity API.")
    hdr = ["Region", "gCO2/kWh now", "Index", "Largest source", "Greenest 3 h in next 24 h, UTC (avg g)"]
    nrows = [[f"{day(a)} {hm(a)}", "" if f is None else f, "" if ac is None else ac, ix or ""] for a, f, ac, ix in nat]
    mixl = ", ".join(f"{k} {v:.1f}%" for k, v in gm if v >= 0.5)
    body = (f"<h1>Carbon intensity of UK electricity by region now</h1><p>{e(intro)}</p>" +
            (f"<p>{e('Great Britain generation mix now: ' + mixl + '.')}</p>" if gm else "") +
            "<h2>Regions, lowest carbon first</h2>" + table(hdr, irow, num_cols=(1,)) +
            f"<h2>Great Britain, {e(day(now))} (half-hourly, UTC)</h2>" + table(["Half-hour start (UTC)", "Forecast gCO2/kWh", "Actual gCO2/kWh", "Index"], nrows, num_cols=(1, 2)) +
            f'<p><a href="/stats/electricity/">Day-ahead electricity prices (Europe)</a> · <a href="/data/stats-carbon-uk.json">JSON</a> · <a href="{BASE}index.md">Markdown</a> · {e(src)} {e(NOTE)}</p>')
    page(BASE, f"Carbon intensity of UK electricity by region now ({day(now)})", intro[:300], body, upd)
    bs.write_text(BASE + "index.md", bs.md_doc("Carbon intensity of UK electricity by region now", intro,
                  (["Great Britain generation mix now: " + mixl + ".", ""] if gm else []) + ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)] + imd +
                  ["", f"## Great Britain, {day(now)} (half-hourly, UTC)", "| Half-hour start (UTC) | Forecast | Actual | Index |", "|---|---|---|---|"] + [f"| {' | '.join(str(c) for c in r)} |" for r in nrows],
                  BASE_URL + BASE, upd, upstream="Carbon Intensity API (NESO, EDF Europe, University of Oxford): CC BY 4.0") + f"\n{src} {NOTE}\n")
    return {"regions": n}
