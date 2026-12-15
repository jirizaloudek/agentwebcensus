"""/stats/rates/: daily overnight rates (SOFR, €STR) and US Treasury yields (data/stats/rates.json, scripts/fetch_rates.py). One page + .md + JSON."""
import json, os
from sitelib import *
import build_site_stats as bs

ORDER = ["sofr", "estr", "ust3m", "ust2y", "ust5y", "ust10y", "ust30y"]

def build(upd, day):
    D = json.load(open("data/stats/rates.json")); S = D["series"]
    os.makedirs(OUT + "/data", exist_ok=True)
    json.dump(D, open(OUT + "/data/stats-rates.json", "w"), separators=(",", ":"))
    keys = [k for k in ORDER if k in S]
    rows, md = [], []
    for k in keys:
        o = S[k]["obs"]; d, v = o[-1]; pv = o[-2][1]; w = o[-6][1] if len(o) >= 6 else None
        bp = lambda x: f"{round(x * 100):+d} bp".replace("-0 bp", "0 bp").replace("+0 bp", "0 bp")
        c1 = bp(v - pv); c5 = "" if w is None else bp(v - w)
        rows.append([e(S[k]["name"]), f"{v:.3f}%".replace(".000%", ".00%"), bs.period_h(d), c1, c5])
        md.append(f"| {S[k]['name']} | {v:.3f}% | {d} | {c1} | {c5} |")
    spread = ""
    if "ust10y" in S and "ust2y" in S:
        a, b = S["ust10y"]["obs"][-1], S["ust2y"]["obs"][-1]
        spread = f" The US 10-year minus 2-year Treasury spread is {(a[1] - b[1]) * 100:+.0f} basis points ({a[0]})."
    intro = ("Latest overnight benchmark rates (SOFR, euro short-term rate €STR) and US Treasury constant-maturity yields from the official publishers, "
             "refreshed daily, with change over 1 and 5 observations and 90-observation history in JSON." + spread)
    hdr = ["Rate", "Latest", "As of", "vs previous", "vs 5 obs. ago"]
    charts = "".join(bs.chart(S[k]["obs"][-60:], S[k]["name"] + ", last 60 observations", "%") for k in keys)
    body = (f"<h1>Interest rates today: SOFR, €STR and US Treasury yields</h1><p>{e(intro)}</p>" + table(hdr, rows, num_cols=(1, 3, 4)) + charts +
            '<p>Machine-readable: <a href="/data/stats-rates.json">/data/stats-rates.json</a> · Markdown: <a href="/stats/rates/index.md">index.md</a> · '
            'Central bank policy rates: <a href="/stats/central-banks/">/stats/central-banks/</a>. Sources: ' + "; ".join(sorted({e(S[k]["source"]) for k in keys})) +
            ". Rates are published with a lag of one business day; not financial advice.</p>")
    _d = meta_desc(f"Latest SOFR, €STR and US Treasury yields from 3 months to 30 years ({len(keys)} series), with change vs previous day and 5-observation history. Updated daily.")
    page("/stats/rates/", "Interest rates today: SOFR, €STR, US Treasury yields", _d, body, upd,
         dataset_ld("Overnight benchmark rates and US Treasury yields", _d, "/stats/rates/", upd, json_path="/data/stats-rates.json"))
    bs.write_text("/stats/rates/index.md", bs.md_doc("Interest rates today: SOFR, €STR and US Treasury yields", intro,
                  ["| Rate | Latest | As of | vs previous | vs 5 obs. ago |", "|---|---|---|---|---|"] + md, BASE_URL + "/stats/rates/", upd, upstream="New York Fed SOFR, ECB €STR, Federal Reserve H.15 via FRED: reuse with attribution"))
    return {"series": len(keys)}
