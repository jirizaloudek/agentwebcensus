"""/stats/electricity/: day-ahead wholesale electricity prices by bidding zone (data/stats/electricity.json, scripts/fetch_electricity.py).
Index + one page per zone (+ .md twins, JSON)."""
import json, os, datetime as dt
from sitelib import *
import build_site_stats as bs
from fetch_electricity import offset

NOTE = ("Wholesale day-ahead (EPEX SPOT auction) price, not a consumer tariff: retail prices additionally include grid fees, taxes, levies and supplier margin. "
        "Times are CET/CEST (Europe/Berlin). Not financial advice.")
PENDING = "Tomorrow's prices are published after ~12:45 CET; next update tomorrow."


def hourly(day):
    """[(local 'HH:00', value)] for one day record"""
    out = []
    for i, v in enumerate(day["h"]):
        t = day["start"] + i * 3600
        out.append((f"{((t + offset(t) * 3600) // 3600) % 24:02d}:00", v))
    return out


def avg(x): return sum(x) / len(x)
def eur(v): return f"{v:.1f}"
def pc(v): return f"{v:+.1f}%"


def build(upd, day):
    D = json.load(open("data/stats/electricity.json")); Z = D["zones"]
    try:
        L = json.load(open("data/stats/latest.json")); cs = {c["iso2"]: bs.slugify(c["name"]) for k, c in L["countries"].items() if c.get("iso2")}
        have = {k for k, s in L["series"].items() if s}
        cs = {i: s for i, s in cs.items() if any(L["countries"][k].get("iso2") == i and k in have for k in L["countries"])}
    except Exception:  # noqa: BLE001
        cs = {}
    os.makedirs(OUT + "/data", exist_ok=True)
    json.dump(D, open(OUT + "/data/stats-electricity.json", "w"), separators=(",", ":"))
    cet_today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1)).date().isoformat()
    irow, imd, n = [], [], 0
    for bzn, Zn in sorted(Z.items(), key=lambda kv: kv[1]["country"] + kv[1]["name"]):
        days = Zn["days"]; ks = sorted(days)
        today = cet_today if cet_today in days else ks[-1]
        i = ks.index(today)
        tm = ks[i + 1] if i + 1 < len(ks) and (dt.date.fromisoformat(ks[i + 1]) - dt.date.fromisoformat(today)).days == 1 else None
        yd = ks[i - 1] if i > 0 else None
        davg = {k: avg(days[k]["h"]) for k in ks}
        th = hourly(days[today]); vals = [v for _, v in th]
        a = davg[today]; mn = min(th, key=lambda x: x[1]); mx = max(th, key=lambda x: x[1])
        neg = sum(1 for v in vals if v < 0)
        a7 = avg([davg[k] for k in ks[max(0, i - 6):i + 1]]); a30 = avg([davg[k] for k in ks[max(0, i - 29):i + 1]])
        chg = None
        if yd and davg[yd] > 0: chg = (a - davg[yd]) / davg[yd] * 100
        url = f"/stats/electricity/{Zn['slug']}/"
        cn, cname = Zn["name"], Zn["country"]
        tit_name = "Germany" if bzn == "DE-LU" else Zn["name"]
        facts = [f"Day-ahead wholesale price in the {Zn['name']} bidding zone ({bzn}) for {bs.period_h(today)}: {eur(a)} EUR/MWh on average ({a / 10:.2f} c€/kWh).",
                 f"Cheapest hour: {mn[0]}-{int(mn[0][:2]) + 1:02d}:00 at {eur(mn[1])} EUR/MWh; most expensive hour: {mx[0]}-{(int(mx[0][:2]) + 1) % 24:02d}:00 at {eur(mx[1])} EUR/MWh (CET/CEST).",
                 f"Hours with a negative price on {bs.period_h(today)}: {neg} of {len(vals)}."]
        if yd: facts.append(f"Yesterday ({bs.period_h(yd)}) the average was {eur(davg[yd])} EUR/MWh" + (f"; today is {pc(chg)} vs yesterday." if chg is not None else "."))
        if tm: facts.append(f"Tomorrow ({bs.period_h(tm)}) the average is {eur(avg(days[tm]['h']))} EUR/MWh.")
        else: facts.append(PENDING)
        facts += [f"Average of the last {len(ks[max(0, i - 6):i + 1])} days (to {today}): {eur(a7)} EUR/MWh; of the last {len(ks[max(0, i - 29):i + 1])} days: {eur(a30)} EUR/MWh.",
                  f"Equivalent of today's wholesale average: {a / 10:.2f} euro cents per kWh. Retail electricity prices are higher because they include grid fees, taxes and levies."]
        rows = [[h, eur(v), eur(days[tm]["h"][j]) if tm and j < len(days[tm]["h"]) else ""] for j, (h, v) in enumerate(th)]
        # hourly table: tomorrow aligned by index
        hdr = ["Hour (CET/CEST)", f"{today} EUR/MWh"] + ([f"{tm} EUR/MWh"] if tm else [])
        if not tm: rows = [r[:2] for r in rows]
        hmd = ([f"| {hdr[0]} | {hdr[1]}" + (f" | {hdr[2]} |" if tm else " |"), "|---|---|" + ("---|" if tm else "")] +
               [f"| {r[0]} | {r[1]}" + (f" | {r[2]} |" if tm else " |") for r in rows])
        ch = bs.chart([(k, davg[k]) for k in ks[max(0, i - 29):i + 1]], f"{Zn['name']} daily average day-ahead price, last 30 days", " EUR/MWh")
        cl = ""
        if Zn["iso2"] in cs: cl = f' · <a href="/stats/{cs[Zn["iso2"]]}/">{e(cname)}: inflation, interest rates, GDP</a>'
        h1 = f"Electricity price today in {tit_name}: {eur(a)} €/MWh average ({bs.period_h(today)})"
        h1 = h1.replace(f"in {tit_name}", f"in {tit_name} (day-ahead, {bzn})")
        src = f"Source: Energy-Charts, Fraunhofer ISE (https://api.energy-charts.info/); {Zn['licence']}."
        body = (f"<h1>{e(h1)}</h1><ul class=\"facts\">" + "".join(f"<li>{e(f)}</li>" for f in facts) + "</ul>" + ch +
                f"<h2>Hourly prices, {e(today)}" + (f" and {e(tm)}" if tm else "") + "</h2>" + table(hdr, rows, num_cols=tuple(range(1, len(hdr)))) +
                f'<p><a href="/stats/electricity/">All bidding zones</a>{cl} · <a href="{url}index.md">Markdown</a> · <a href="/data/stats-electricity.json">JSON</a> · {e(src)} {e(NOTE)}</p>')
        page(url, f"Electricity price today in {tit_name}: day-ahead {eur(a)} EUR/MWh ({today})", facts[0] + " " + facts[1], body, upd)
        bs.write_text(url + "index.md", bs.md_doc(h1, facts[0], [f"- {f}" for f in facts[1:]] + ["", f"## Hourly prices, {today}" + (f" and {tm}" if tm else "")] + hmd +
                      ["", "## Daily averages, last 30 days (EUR/MWh)"] + [f"- {k}: {eur(davg[k])}" for k in ks[max(0, i - 29):i + 1]], BASE_URL + url, upd, upstream="Bundesnetzagentur | SMARD.de via Energy-Charts (Fraunhofer ISE): CC BY 4.0") + f"\n{src} {NOTE}\n")
        irow.append([f'<a href="{url}">{e(Zn["name"])}</a>', e(cname), eur(a), eur(avg(days[tm]["h"])) if tm else "–", pc(chg) if chg is not None else "–",
                     f"{mn[0]} ({eur(mn[1])})", f"{mx[0]} ({eur(mx[1])})"])
        imd.append(f"| [{Zn['name']}]({BASE_URL}{url}) | {cname} | {eur(a)} | {eur(avg(days[tm]['h'])) if tm else '–'} | {pc(chg) if chg is not None else '–'} | {mn[0]} ({eur(mn[1])}) | {mx[0]} ({eur(mx[1])}) |")
        n += 1
    intro = (f"Day-ahead wholesale electricity prices (EUR/MWh) by European bidding zone for {bs.period_h(cet_today)}: daily average, change vs yesterday, cheapest and most expensive hour "
             f"(CET/CEST), plus tomorrow's average once published. {PENDING} Each zone page has the hourly table, negative-price hours, 7- and 30-day averages and 30 days of history. Refreshed daily.")
    hdr = ["Zone", "Country", "Today avg EUR/MWh", "Tomorrow avg", "vs yesterday", "Cheapest hour (EUR/MWh)", "Priciest hour (EUR/MWh)"]
    body = (f"<h1>Electricity prices today by European bidding zone (day-ahead)</h1><p>{e(intro)}</p>" + table(hdr, irow, num_cols=(2, 3, 4)) +
            f'<p><a href="/data/stats-electricity.json">JSON</a> · <a href="/stats/electricity/index.md">Markdown</a> · Source: Energy-Charts, Fraunhofer ISE; data from Bundesnetzagentur | SMARD.de, CC BY 4.0, published without changes. '
            f'Only zones whose licence permits redistribution with attribution are listed. {e(NOTE)}</p>')
    page("/stats/electricity/", "Electricity prices today by European bidding zone (day-ahead, EUR/MWh)", intro[:300], body, upd)
    bs.write_text("/stats/electricity/index.md", bs.md_doc("Electricity prices today by European bidding zone (day-ahead)", intro,
                  ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)] + imd, BASE_URL + "/stats/electricity/", upd, upstream="Bundesnetzagentur | SMARD.de via Energy-Charts (Fraunhofer ISE): CC BY 4.0") +
                  f"\nSource: Energy-Charts, Fraunhofer ISE (https://api.energy-charts.info/); Bundesnetzagentur | SMARD.de, CC BY 4.0. {NOTE}\n")
    return {"zones": n}
