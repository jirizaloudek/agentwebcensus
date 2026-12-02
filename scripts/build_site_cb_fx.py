"""/stats/fx/official/: official daily exchange rates of other central banks (data/stats/cb_fx.json, scripts/fetch_cb_fx.py).
Index + one page per bank + one page per currency pair (+ .md twins, JSON)."""
import json, os
from sitelib import *
import build_site_stats as bs
from build_site_fx import NAMES, fmt, pct

MINOBS = 5
NOTE = "Official reference rate, not a transaction rate; not financial advice."


def build(upd, day):
    D = json.load(open("data/stats/cb_fx.json"))
    try:
        E = json.load(open("data/stats/fx.json")); ER = E["rates"]; ED = E["dates"]; ER["EUR"] = {d: 1.0 for d in ED}
    except Exception:  # noqa: BLE001
        ER, ED = {}, []
    os.makedirs(OUT + "/data", exist_ok=True)
    json.dump(D, open(OUT + "/data/stats-cb-fx.json", "w"), separators=(",", ":"))
    banks = D["banks"]
    brow, bmd, npairs = [], [], 0
    for slug, B in banks.items():
        home, R, dates = B["home"], B["rates"], B["dates"]
        ccy = sorted((c for c in R if len(R[c]) >= MINOBS), key=lambda c: NAMES.get(c, c))
        if not ccy: continue
        last = max(max(R[c]) for c in ccy)
        bpath = f"/stats/fx/official/{slug}/"
        nm = lambda c: NAMES.get(c, c)
        # --- bank page
        rows, md = [], []
        for c in ccy:
            ser = sorted(R[c].items()); v = ser[-1][1]
            ch1 = pct(v, ser[-2][1]) if len(ser) >= 2 else None
            ch5 = pct(v, ser[-6][1]) if len(ser) >= 6 else None
            s = lambda x: "" if x is None else f"{x:+.2f}%"
            u = f"{bpath}{c.lower()}-{home.lower()}/"
            rows.append([f'<a href="{u}">{c}/{home}</a>', e(nm(c)), fmt(v), s(ch1), s(ch5)])
            md.append(f"| {c}/{home} | {nm(c)} | {fmt(v)} | {s(ch1)} | {s(ch5)} | {BASE_URL}{u} |")
        intro = (f"Official exchange rates published by the {B['name']} ({home} per 1 unit of foreign currency) for {bs.period_h(last)}: {len(ccy)} currencies, "
                 f"with change vs the previous observation and vs 5 observations earlier, plus up to {KEEPN(B)} days of history. Re-fetched daily.")
        hdr = ["Pair", "Currency", f"1 unit in {home} ({last})", "vs previous", "vs 5 obs. ago"]
        body = (f"<h1>{e(B['name'])} official exchange rates today ({home})</h1><p>{e(intro)}</p>" + table(hdr, rows, num_cols=(2, 3, 4)) +
                f'<p><a href="/stats/fx/official/">All central bank rates</a> · <a href="/stats/fx/">ECB euro rates</a> · <a href="{bpath}index.md">Markdown</a> · <a href="/data/stats-cb-fx.json">JSON</a> · '
                f'Source: <a href="{e(B["source_url"])}">{e(B["source"])}</a>. {e(B["licence"])} {NOTE}</p>')
        page(bpath, f"{B['name']} exchange rates today ({home}, {len(ccy)} currencies)", intro[:300], body, upd)
        bs.write_text(bpath + "index.md", bs.md_doc(f"{B['name']} official exchange rates ({home})", intro,
                      [f"| Pair | Currency | 1 unit in {home} | vs previous | vs 5 obs. ago | Page |", "|---|---|---|---|---|---|"] + md,
                      BASE_URL + bpath, upd, upstream="each central bank's terms as stated on the page; CNB: Zdroj: ČNB, content not altered") + f"\nSource: {B['source']} ({B['source_url']}). {B['licence']} {NOTE}\n")
        brow.append([f'<a href="{bpath}">{e(B["name"])}</a>', home, bs.period_h(last), str(len(ccy))])
        bmd.append(f"| [{B['name']}]({BASE_URL}{bpath}) | {home} | {last} | {len(ccy)} |")
        # --- pair pages
        for c in ccy:
            ser = sorted(R[c].items()); v = ser[-1][1]; ld = ser[-1][0]
            vals = [x[1] for x in ser]
            at = lambda k: ser[-1 - k][1] if len(ser) > k else None
            amt = B.get("amounts", {}).get(c, 1)
            facts = [f"1 {c} ({nm(c)}) = {fmt(v)} {home} on {bs.period_h(ld)} ({B['name']} official rate).",
                     f"1 {home} = {1 / v:.6g} {c}."]
            if amt != 1: facts.append(f"The bank publishes this rate per {amt} {c} ({fmt(v * amt)} {home}); shown here per 1 unit.")
            if at(1): facts.append(f"Change vs previous observation: {pct(v, at(1)):+.2f}%.")
            if at(5): facts.append(f"Change vs 5 observations earlier: {pct(v, at(5)):+.2f}%.")
            facts.append(f"Range over the last {len(ser)} observations: {fmt(min(vals))} to {fmt(max(vals))} {home}.")
            ecb_link = ""
            if home in ER and c in ER:
                ed = ld if ld in ER[c] and ld in ER[home] else (ED[-1] if ED and ED[-1] in ER[c] and ED[-1] in ER[home] else None)
                if ed:
                    ecb = ER[home][ed] / ER[c][ed]
                    facts.append(f"Cross-check: the ECB reference rates of {bs.period_h(ed)} imply 1 {c} = {fmt(ecb)} {home}; the {B['short']} rate is {pct(v, ecb):+.2f}% vs that ECB-implied rate.")
            if c in ER and c != "EUR" and c in NAMES:
                ecb_link = f' · <a href="/stats/fx/eur-{c.lower()}/">ECB EUR/{c}</a>'
            u = f"{bpath}{c.lower()}-{home.lower()}/"
            chart = bs.chart(ser[-36:], f"{c}/{home} last {min(36, len(ser))} observations ({B['short']})", "")
            hist = table(["Date", f"1 {c} in {home}"], [[bs.period_h(d), fmt(x)] for d, x in reversed(ser[-30:])], num_cols=(1,))
            title = f"{B['name']} official {c}/{home} rate today: 1 {nm(c)} in {home}"
            body = (f"<h1>{c}/{home}: 1 {e(nm(c))} = {fmt(v)} {home} ({e(B['short'])}, {e(bs.period_h(ld))})</h1><ul class=\"facts\">" +
                    "".join(f"<li>{e(f)}</li>" for f in facts) + "</ul>" + chart + "<h2>Last 30 observations</h2>" + hist +
                    f'<p><a href="{bpath}">All {e(B["name"])} rates</a> · <a href="/stats/fx/official/">All central banks</a>{ecb_link} · <a href="{u}index.md">Markdown</a> · '
                    f'<a href="/data/stats-cb-fx.json">JSON</a> · Source: <a href="{e(B["source_url"])}">{e(B["source"])}</a>. {e(B["licence"])} {NOTE}</p>')
            page(u, title, facts[0] + " " + facts[1], body, upd)
            bs.write_text(u + "index.md", bs.md_doc(f"{c}/{home} official rate ({B['name']})", " ".join(facts[:2]),
                          [f"- {f}" for f in facts[2:]] + ["", f"| Date | 1 {c} in {home} |", "|---|---|"] + [f"| {d} | {fmt(x)} |" for d, x in reversed(ser[-30:])],
                          BASE_URL + u, upd, upstream="each central bank's terms as stated on the page; CNB: Zdroj: ČNB, content not altered") + f"\nSource: {B['source']} ({B['source_url']}). {B['licence']} {NOTE}\n")
            npairs += 1
    intro = ("Official daily exchange rates set by central banks outside the euro area: Czech National Bank, National Bank of Poland, Bank of Canada, Norges Bank and the "
             "Central Bank of the Republic of Turkey. Each bank has a page with all its currencies and one page per currency pair (rate per 1 unit, change, range, last 30 days, "
             "cross-check against ECB reference rates). Re-fetched daily.")
    body = (f"<h1>Official central bank exchange rates today</h1><p>{e(intro)}</p>" + table(["Bank", "Home currency", "Latest rates", "Currencies"], brow, num_cols=(3,)) +
            f'<p><a href="/stats/fx/">Euro exchange rates (ECB)</a> · <a href="/data/stats-cb-fx.json">JSON</a> · <a href="/stats/fx/official/index.md">Markdown</a>. {NOTE} '
            'Licences: see each bank page (CNB, NBP, Bank of Canada: free reuse with attribution; Norges Bank: CC BY 4.0).</p>')
    page("/stats/fx/official/", "Official central bank exchange rates today (CNB, NBP, Bank of Canada, Norges Bank, CBRT)", intro[:300], body, upd)
    bs.write_text("/stats/fx/official/index.md", bs.md_doc("Official central bank exchange rates today", intro,
                  ["| Bank | Home currency | Latest rates | Currencies |", "|---|---|---|---|"] + bmd, BASE_URL + "/stats/fx/official/", upd, upstream="each central bank's terms as stated on the page; CNB: Zdroj: ČNB, content not altered"))
    return {"banks": len(brow), "pairs": npairs}


def KEEPN(B):
    return len(B["dates"])
