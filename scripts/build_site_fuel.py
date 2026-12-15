"""/stats/fuel/: official retail fuel prices (EU Weekly Oil Bulletin, US EIA) (data/stats/fuel.json, scripts/fetch_fuel.py).
Index table + one page per EU country + United States (+ .md twins, JSON /data/stats-fuel.json)."""
import json, os
from sitelib import *
import build_site_stats as bs

GAL = 3.78541
FL = [("euro95", "Petrol (Euro-super 95)"), ("diesel", "Diesel"), ("lpg", "LPG"), ("heating_oil", "Heating gas oil")]
EUNAME = {"AT": "Austria", "BE": "Belgium", "BG": "Bulgaria", "HR": "Croatia", "CY": "Cyprus", "CZ": "Czechia", "DK": "Denmark", "EE": "Estonia", "FI": "Finland",
          "FR": "France", "DE": "Germany", "GR": "Greece", "HU": "Hungary", "IE": "Ireland", "IT": "Italy", "LV": "Latvia", "LT": "Lithuania", "LU": "Luxembourg",
          "MT": "Malta", "NL": "Netherlands", "PL": "Poland", "PT": "Portugal", "RO": "Romania", "SK": "Slovakia", "SI": "Slovenia", "ES": "Spain", "SE": "Sweden"}
NOTE = ("Average pump prices including taxes and duties, reported by national authorities; individual stations differ. Weekly prices are as of the Monday shown "
        "(EU) or the Monday of the survey week (US).")
EULIC = "EU Commission reuse (Decision 2011/833/EU, CC BY 4.0), source acknowledged."


def eur(v): return f"{v:.3f}"
def pc(a, b): return (a / b - 1) * 100 if a and b else None
def sg(x): return "" if x is None else f"{x:+.1f}%"


def build(upd, day):
    D = json.load(open("data/stats/fuel.json"))
    L = json.load(open("data/stats/latest.json"))
    iso2slug = {v["iso2"]: bs.slugify(v["name"]) for v in L["countries"].values() if v.get("iso2")}
    os.makedirs(OUT + "/data", exist_ok=True)
    json.dump(D, open(OUT + "/data/stats-fuel.json", "w"), separators=(",", ":"))
    n = 0
    eu = D.get("eu")
    idx_rows, idx_md = [], []
    if eu:
        C, dates = eu["countries"], eu["dates"]
        last = max(max(s) for s in C["DE"].values())
        wk = bs.period_h(last)

        def ser(code, f): return sorted(C.get(code, {}).get(f, {}).items())

        def cur(code, f, i=0):
            s = ser(code, f)
            return s[-1 - i][1] if len(s) > i and s[-1][0] == last else None
        avg = {f: cur("EU", f) for f, _ in FL}
        cc = sorted((c for c in EUNAME if cur(c, "euro95")), key=lambda c: EUNAME[c])
        rank = {f: {c: i + 1 for i, c in enumerate(sorted((c for c in EUNAME if cur(c, f)), key=lambda c: -cur(c, f)))} for f, _ in FL}
        for code in cc:
            name, slug = EUNAME[code], iso2slug.get(code, bs.slugify(EUNAME[code]))
            path = f"/stats/fuel/{slug}/"
            p, d_, l_ = cur(code, "euro95"), cur(code, "diesel"), cur(code, "lpg")
            pp, dp = cur(code, "euro95", 1), cur(code, "diesel", 1)
            idx_rows.append([f'<a href="{path}">{e(name)}</a>', eur(p), eur(d_) if d_ else "–", eur(l_) if l_ else "–", sg(pc(p, pp)), sg(pc(d_, dp))])
            idx_md.append(f"| [{name}]({BASE_URL}{path}) | {eur(p)} | {eur(d_) if d_ else ''} | {eur(l_) if l_ else ''} | {sg(pc(p, pp))} | {sg(pc(d_, dp))} |")
            facts = []
            for f, lab in FL:
                v = cur(code, f)
                if not v: continue
                s = ser(code, f); vp = cur(code, f, 1); v0 = s[0][1] if len(s) > 1 else None
                t = f"{lab} in {name}: {eur(v)} EUR per litre in the week of {wk}"
                if vp: t += f", {sg(pc(v, vp))} vs the previous week ({eur(vp)})"
                if v0: t += f"; {sg(pc(v, v0))} since {bs.period_h(s[0][0])} ({len(s)} weekly observations)"
                if avg[f]: t += f". EU average (weighted) {eur(avg[f])}: {name} is {abs(pc(v, avg[f])):.1f}% {'above' if v > avg[f] else 'below'} it"
                t += f"; rank {rank[f][code]} of {len(rank[f])} EU countries (1 = most expensive)."
                facts.append(t)
            hrows = []
            for dd, v in reversed(ser(code, "euro95")[-13:]):
                hrows.append([bs.period_h(dd), eur(v), eur(C[code]["diesel"][dd]) if dd in C[code].get("diesel", {}) else "–",
                              eur(C[code]["lpg"][dd]) if dd in C[code].get("lpg", {}) else "–"])
            chart = bs.chart(ser(code, "euro95"), f"Petrol price in {name}, EUR per litre", "EUR")
            title = f"Petrol and diesel prices in {name} today (week of {wk})"
            if code == "IT" and os.path.exists("data/stats/fuel_it.json"):
                chart += '<p><b>By comune:</b> <a href="/stats/fuel/italy/cities/">fuel prices today in every Italian comune (station prices from MIMIT Osservaprezzi carburanti)</a>.</p>'
            if code == "FR" and os.path.exists("data/stats/fuel_fr.json"):
                chart += '<p><b>By city:</b> <a href="/stats/fuel/france/cities/">fuel prices today in every French city (5,000+ towns, station prices from prix-carburants.gouv.fr)</a>.</p>'
            stats_link = f' · <a href="/stats/{slug}/">{e(name)}: inflation, interest rates, GDP</a>' if code in iso2slug else ""
            src = f'Source: <a href="{e(eu["source_url"])}">{e(eu["source"])}</a>. {EULIC} {NOTE}'
            body = (f"<h1>{e(title)}</h1><p>{e(facts[0])}</p><ul class=\"facts\">" + "".join(f"<li>{e(x)}</li>" for x in facts) + "</ul>" + chart +
                    "<h2>Weekly history (EUR per litre)</h2>" + table(["Week of", "Petrol 95", "Diesel", "LPG"], hrows, num_cols=(1, 2, 3)) +
                    f'<p><a href="/stats/fuel/">Fuel prices in all EU countries</a> · <a href="{path}index.md">Markdown</a> · <a href="/data/stats-fuel.json">JSON</a>{stats_link} · {src}</p>')
            page(path, title, facts[0][:300], body, upd)
            bs.write_text(path + "index.md", bs.md_doc(title, facts[0], [f"- {x}" for x in facts[1:]] + ["", "| Week of | Petrol 95 | Diesel | LPG |", "|---|---|---|---|"] +
                          [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} |" for r in hrows], BASE_URL + path, upd, upstream="European Commission Weekly Oil Bulletin: CC BY 4.0; US EIA: public domain") + f"\nSource: {eu['source']} ({eu['source_url']}). {EULIC} {NOTE}\n")
            n += 1
        # EU average / euro area rows
        for code, lab in (("EU", "EU-27 weighted average"), ("EA", "Euro area weighted average")):
            p, d_ = cur(code, "euro95"), cur(code, "diesel")
            if p:
                idx_rows.append([f"<b>{lab}</b>", eur(p), eur(d_) if d_ else "–", eur(cur(code, 'lpg')) if cur(code, 'lpg') else "–",
                                 sg(pc(p, cur(code, "euro95", 1))), sg(pc(d_, cur(code, "diesel", 1)))])
                idx_md.append(f"| {lab} | {eur(p)} | {eur(d_) if d_ else ''} | {eur(cur(code, 'lpg')) if cur(code, 'lpg') else ''} | {sg(pc(p, cur(code, 'euro95', 1)))} | {sg(pc(d_, cur(code, 'diesel', 1)))} |")
        hi = max(cc, key=lambda c: cur(c, "euro95")); lo = min(cc, key=lambda c: cur(c, "euro95"))
        dh = max(cc, key=lambda c: cur(c, "diesel") or 0); dl = min(cc, key=lambda c: cur(c, "diesel") or 9)
        intro = (f"Official average retail fuel prices including taxes, week of {wk}: the EU-27 weighted average is {eur(avg['euro95'])} EUR per litre for petrol (Euro-super 95) and "
                 f"{eur(avg['diesel'])} EUR per litre for diesel. Petrol is most expensive in {EUNAME[hi]} ({eur(cur(hi, 'euro95'))}) and cheapest in {EUNAME[lo]} ({eur(cur(lo, 'euro95'))}); "
                 f"diesel is most expensive in {EUNAME[dh]} ({eur(cur(dh, 'diesel'))}) and cheapest in {EUNAME[dl]} ({eur(cur(dl, 'diesel'))}).")
    us = D.get("us")
    usblock, usmd, usfacts = "", "", []
    if us:
        G, Dz = sorted(us["series"]["gasoline"].items()), sorted(us["series"]["diesel"].items())
        ud = G[-1][0]
        for lab, s in (("Regular gasoline", G), ("On-highway diesel", Dz)):
            v = s[-1][1]; t = f"{lab} in the United States: {v:.3f} USD per gallon ({v / GAL:.3f} USD per litre) in the week of {bs.period_h(s[-1][0])}"
            if len(s) > 1: t += f", {sg(pc(v, s[-2][1]))} vs the previous week ({s[-2][1]:.3f})"
            if len(s) > 4: t += f"; {sg(pc(v, s[0][1]))} since {bs.period_h(s[0][0])}"
            usfacts.append(t + ".")
        upath = "/stats/fuel/united-states/"
        hr = [[bs.period_h(d), f"{v:.3f}", f"{v / GAL:.3f}", f"{dict(Dz).get(d, 0):.3f}" if d in dict(Dz) else "–", f"{dict(Dz)[d] / GAL:.3f}" if d in dict(Dz) else "–"] for d, v in reversed(G[-13:])]
        usl = (f'<a href="/stats/united-states/">United States: inflation, interest rates, GDP</a> · ' if "united-states" in iso2slug.values() else "")
        title = f"Gasoline and diesel prices in the United States today (week of {bs.period_h(ud)})"
        src = f'Source: <a href="{e(us["source_url"])}">{e(us["source"])}</a>. {e(us["licence"])} {NOTE}'
        body = (f"<h1>{e(title)}</h1><p>{e(usfacts[0])}</p><ul class=\"facts\">" + "".join(f"<li>{e(x)}</li>" for x in usfacts) + "</ul>" +
                bs.chart(G, "US regular gasoline, USD per gallon", "USD") + "<h2>Weekly history</h2>" +
                table(["Week of", "Gasoline USD/gal", "Gasoline USD/L", "Diesel USD/gal", "Diesel USD/L"], hr, num_cols=(1, 2, 3, 4)) +
                f'<p><a href="/stats/fuel/">Fuel prices: EU countries</a> · {usl}<a href="{upath}index.md">Markdown</a> · <a href="/data/stats-fuel.json">JSON</a> · {src}</p>')
        page(upath, title, usfacts[0][:300], body, upd)
        bs.write_text(upath + "index.md", bs.md_doc(title, usfacts[0], [f"- {x}" for x in usfacts[1:]] + ["", "| Week of | Gasoline USD/gal | Gasoline USD/L | Diesel USD/gal | Diesel USD/L |", "|---|---|---|---|---|"] +
                      [f"| {' | '.join(r)} |" for r in hr], BASE_URL + upath, upd, upstream="European Commission Weekly Oil Bulletin: CC BY 4.0; US EIA: public domain") + f"\nSource: {us['source']} ({us['source_url']}). {us['licence']} {NOTE}\n")
        n += 1
        usblock = f'<h2>United States</h2><p><a href="{upath}">{e(usfacts[0])}</a> {e(usfacts[1])}</p>'
        usmd = f"\n## United States\n\n- {usfacts[0]}\n- {usfacts[1]}\n- Page: {BASE_URL}{upath}\n"
    if not eu:
        return {"pages": n}
    hdr = ["Country", "Petrol 95 €/L", "Diesel €/L", "LPG €/L", "Petrol w/w", "Diesel w/w"]
    body = (f"<h1>Petrol and diesel prices in EU countries today (week of {e(wk)})</h1><p>{e(intro)}</p>" + table(hdr, idx_rows, num_cols=(1, 2, 3, 4, 5)) + usblock +
            f'<p><a href="/stats/">Economic indicators by country</a> · <a href="/stats/fuel/index.md">Markdown</a> · <a href="/data/stats-fuel.json">JSON</a> · '
            f'Source: <a href="{e(eu["source_url"])}">{e(eu["source"])}</a>. {EULIC} {NOTE}</p>')
    _d = meta_desc(f"EU-27 average petrol {eur(avg['euro95'])} and diesel {eur(avg['diesel'])} EUR per litre, week of {wk}. Prices for {len(cc)} EU countries and the US. Source: EC Oil Bulletin.")
    page("/stats/fuel/", f"EU petrol and diesel prices, week of {wk}", _d, body, upd,
         dataset_ld("Petrol and diesel retail prices in EU countries and the US", _d, "/stats/fuel/", upd, temporal=str(last), json_path="/data/stats-fuel.json"))
    bs.write_text("/stats/fuel/index.md", bs.md_doc("Petrol and diesel prices in EU countries today", intro,
                  ["| Country | Petrol 95 EUR/L | Diesel EUR/L | LPG EUR/L | Petrol w/w | Diesel w/w |", "|---|---|---|---|---|---|"] + idx_md, BASE_URL + "/stats/fuel/", upd, upstream="European Commission Weekly Oil Bulletin: CC BY 4.0; US EIA: public domain") +
                  usmd + f"\nSource: {eu['source']} ({eu['source_url']}). {EULIC} {NOTE}\n")
    return {"pages": n + 1, "eu_countries": len(cc), "week": last}
