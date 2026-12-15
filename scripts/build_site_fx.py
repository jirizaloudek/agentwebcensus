"""/stats/fx/: ECB euro reference exchange rates (+ derived cross rates /stats/fx/<base>-<quote>/) (data/stats/fx.json, scripts/fetch_fx.py). Index + one page per currency (+ .md twins, JSON)."""
import json, os
from sitelib import *
import build_site_stats as bs

def spct(x, p=2):
    """Signed percent without a minus sign for values that round to zero."""
    t = f"{x:+.{p}f}"
    return (f"{0:.{p}f}" if float(t) == 0 else t) + "%"


NAMES = {"USD": "US dollar", "JPY": "Japanese yen", "CZK": "Czech koruna", "DKK": "Danish krone", "GBP": "Pound sterling", "HUF": "Hungarian forint",
         "PLN": "Polish zloty", "RON": "Romanian leu", "SEK": "Swedish krona", "CHF": "Swiss franc", "ISK": "Icelandic krona", "NOK": "Norwegian krone",
         "TRY": "Turkish lira", "AUD": "Australian dollar", "BRL": "Brazilian real", "CAD": "Canadian dollar", "CNY": "Chinese yuan renminbi",
         "HKD": "Hong Kong dollar", "IDR": "Indonesian rupiah", "ILS": "Israeli shekel", "INR": "Indian rupee", "KRW": "South Korean won",
         "MXN": "Mexican peso", "MYR": "Malaysian ringgit", "NZD": "New Zealand dollar", "PHP": "Philippine peso", "SGD": "Singapore dollar",
         "THB": "Thai baht", "ZAR": "South African rand", "BGN": "Bulgarian lev"}


def fmt(v):
    return f"{v:.4f}" if v < 100 else f"{v:.2f}"


def pct(a, b):
    return None if not a or not b else (a / b - 1) * 100


def build(upd, day):
    D = json.load(open("data/stats/fx.json"))
    dates, R = D["dates"], D["rates"]
    last = dates[-1]
    src = D["source"]
    ccy = sorted((c for c in R if last in R[c]), key=lambda c: NAMES.get(c, c))
    os.makedirs(OUT + "/data", exist_ok=True)
    json.dump(D, open(OUT + "/data/stats-fx.json", "w"), separators=(",", ":"))

    def at(c, i):
        return R[c].get(dates[i]) if -len(dates) <= i < 0 else None

    rows, mdrows = [], []
    for c in ccy:
        v = R[c][last]
        ch1, ch7 = pct(v, at(c, -2)), pct(v, at(c, -6))
        s = lambda x: "" if x is None else f"{spct(x, 2)}"
        rows.append([f'<a href="/stats/fx/eur-{c.lower()}/">{c}</a>', e(NAMES.get(c, c)), fmt(v), s(ch1), s(ch7)])
        mdrows.append(f"| {c} | {NAMES.get(c, c)} | {fmt(v)} | {s(ch1)} | {s(ch7)} | {BASE_URL}/stats/fx/eur-{c.lower()}/ |")
    hdr = ["Code", "Currency", f"1 EUR = (ECB, {last})", "vs prev. day", "vs 5 days ago"]
    intro = (f"Official euro foreign exchange reference rates published by the European Central Bank for {bs.period_h(last)}: 1 EUR in {len(ccy)} currencies, "
             "with daily change and 90-day history. The ECB publishes them around 16:00 CET on every TARGET working day; we re-fetch them daily.")
    for c in ccy:
        ser = [(d, R[c][d]) for d in dates if d in R[c]]
        v = R[c][last]
        vals = [x[1] for x in ser]
        lo, hi = min(vals), max(vals)
        nm = NAMES.get(c, c)
        ch = lambda k: pct(v, at(c, -1 - k))
        facts = [f"1 EUR = {fmt(v)} {c} ({nm}) on {bs.period_h(last)} (ECB reference rate).",
                 f"1 {c} = {1 / v:.6g} EUR."]
        if at(c, -2): facts.append(f"Change vs previous working day: {spct(ch(1), 2)}.")
        if at(c, -6): facts.append(f"Change vs 5 working days earlier: {spct(ch(5), 2)}.")
        if len(ser) > 20: facts.append(f"Change over the last {len(ser) - 1} working days: {spct(pct(v, ser[0][1]), 2)}.")
        facts.append(f"Range over the last {len(ser)} working days: {fmt(lo)} to {fmt(hi)}.")
        cross = ""
        if c != "USD" and "USD" in R and last in R["USD"]:
            cross = f"Implied {c} per US dollar: {R[c][last] / R['USD'][last]:.4g}."
            facts.append(cross)
        ch_svg = bs.chart([(d.split("-", 1)[1] if False else d, x) for d, x in ser[-36:]], f"EUR/{c} last {min(36, len(ser))} working days", "")
        hist = table(["Date", f"1 EUR in {c}"], [[bs.period_h(d), fmt(x)] for d, x in reversed(ser[-30:])], num_cols=(1,))
        title = f"EUR to {c} exchange rate today: 1 euro in {nm}"
        body = (f"<h1>EUR/{c}: 1 euro = {fmt(v)} {e(nm)} ({e(bs.period_h(last))})</h1><ul class=\"facts\">" + "".join(f"<li>{e(f)}</li>" for f in facts) + "</ul>" +
                ch_svg + "<h2>Last 30 working days</h2>" + hist +
                f'<p><a href="/stats/fx/">All euro exchange rates</a> · <a href="/stats/fx/eur-{c.lower()}/index.md">Markdown</a> · <a href="/data/stats-fx.json">JSON</a> · Source: {e(src)}. Reference rates, not transaction rates; not financial advice.</p>')
        page(f"/stats/fx/eur-{c.lower()}/", title, facts[0] + " " + facts[1], body, upd)
        bs.write_text(f"/stats/fx/eur-{c.lower()}/index.md", bs.md_doc(f"EUR/{c} exchange rate", " ".join(facts[:3]),
                      facts[3:] + ["", "| Date | 1 EUR in " + c + " |", "|---|---|"] + [f"| {d} | {fmt(x)} |" for d, x in reversed(ser[-30:])], f"{BASE_URL}/stats/fx/eur-{c.lower()}/", upd, upstream="European Central Bank euro reference rates: reuse with source attribution"))
    # ---- cross rates derived from the ECB euro reference rates ----
    MAJ = ["GBP", "AUD", "CAD", "CHF", "JPY", "CNY", "INR"]
    pairs = []
    for c in ccy:
        if c == "USD": continue
        pairs.append((c, "USD") if c in ("GBP", "AUD", "NZD") else ("USD", c))
    for i, b in enumerate(MAJ):
        for q in MAJ[i + 1:]:
            if b in ccy and q in ccy: pairs.append((b, q))
    cross_rows, cross_md, nx = [], [], 0
    R["EUR"] = {d: 1.0 for d in dates}
    for b, q in pairs:
        if "USD" in (b, q) and "USD" not in R: continue
        ser = [(d, R[q][d] / R[b][d]) for d in dates if d in R[q] and d in R[b]]
        if len(ser) < 2 or ser[-1][0] != last: continue
        v = ser[-1][1]
        vals = [x[1] for x in ser]
        lo, hi = min(vals), max(vals)
        p1 = pct(v, ser[-2][1])
        p30 = pct(v, ser[-31][1]) if len(ser) > 30 else None
        slug = f"{b.lower()}-{q.lower()}"
        path = f"/stats/fx/{slug}/"
        d1 = f"; {spct(p1, 1)} vs previous day" if p1 is not None else ""
        d30 = f", {spct(p30, 1)} vs 30 working days ago" if p30 is not None else ""
        first = f"1 {b} = {fmt(v)} {q} on {last}, derived from ECB euro reference rates{d1}{d30}."
        facts = [first, f"Inverse: 1 {q} = {1 / v:.6g} {b}.",
                 f"High/low over the available history ({len(ser)} working days, {ser[0][0]} to {last}): {fmt(hi)} / {fmt(lo)}.",
                 f"Cross rate: computed as the ECB EUR/{q} reference rate divided by the EUR/{b} reference rate (no direct ECB {b}/{q} rate exists). "
                 "ECB reference rates are published for information purposes only; the ECB does not recommend using them for transaction purposes."]
        ch_svg = bs.chart([(d, x) for d, x in ser[-36:]], f"{b}/{q} last {min(36, len(ser))} working days", "")
        hist = table(["Date", f"1 {b} in {q}"], [[bs.period_h(d), fmt(x)] for d, x in reversed(ser[-10:])], num_cols=(1,))
        links = " · ".join([f'<a href="/stats/fx/eur-{c.lower()}/">EUR/{c}</a>' for c in (b, q)])
        title = f"{b}/{q} exchange rate today ({last})"
        body = (f"<h1>{b}/{q} exchange rate today ({e(bs.period_h(last))})</h1><p>{e(first)}</p><ul class=\"facts\">" + "".join(f"<li>{e(f)}</li>" for f in facts[1:]) + "</ul>" +
                ch_svg + "<h2>Last 10 working days</h2>" + hist +
                f'<p>ECB euro rates of both currencies: {links} · <a href="/stats/fx/">All exchange rates</a> · <a href="{path}index.md">Markdown</a> · Source: {e(src)}. Cross rate, not a transaction rate; not financial advice.</p>')
        page(path, title, first + " " + facts[1], body, upd)
        bs.write_text(path + "index.md", bs.md_doc(f"{b}/{q} exchange rate", " ".join(facts[:2]), facts[2:] + ["", f"| Date | 1 {b} in {q} |", "|---|---|"] +
                      [f"| {d} | {fmt(x)} |" for d, x in reversed(ser[-10:])], BASE_URL + path, upd, upstream="European Central Bank euro reference rates: reuse with source attribution"))
        cross_rows.append([f'<a href="{path}">{b}/{q}</a>', fmt(v), "" if p1 is None else f"{spct(p1, 2)}"])
        cross_md.append(f"| {b}/{q} | {fmt(v)} | {'' if p1 is None else f'{spct(p1, 2)}'} | {BASE_URL}{path} |")
        nx += 1
    XH = ("<h2>Cross rates (derived)</h2><p>Pairs without EUR, computed from the ECB euro reference rates (not published by the ECB itself).</p>" +
          table(["Pair", f"Rate ({last})", "vs prev. day"], cross_rows, num_cols=(1, 2)))
    XM = ["", "## Cross rates (derived)", "", "| Pair | Rate | vs prev. day | Page |", "|---|---|---|---|"] + cross_md
    body = (f"<h1>Euro exchange rates today (ECB reference rates)</h1><p>{e(intro)}</p>" + table(hdr, rows, num_cols=(2, 3, 4)) + XH +
            '<p>Machine-readable: <a href="/data/stats-fx.json">/data/stats-fx.json</a> (90 days, all currencies) · Markdown: <a href="/stats/fx/index.md">index.md</a> · '
            f'Other central banks: <a href="/stats/fx/official/">official rates of CNB, NBP, Bank of Canada, Norges Bank and CBRT</a> · MCP tool <code>fx_rate</code> on <a href="https://datacensus.org/mcp">datacensus.org/mcp</a>. Source: {e(src)}. Reference rates, not transaction rates; not financial advice.</p>')
    _d = meta_desc(f"ECB euro reference rates for {bs.period_h(last)}: 1 EUR in {len(ccy)} currencies, with daily change, 90-day history and derived cross rates.")
    page("/stats/fx/", f"Euro exchange rates today: ECB rates, {len(ccy)} currencies", _d, body, upd,
         dataset_ld("Euro foreign exchange reference rates (ECB)", _d, "/stats/fx/", upd, temporal=f"{dates[0]}/{last}" if len(dates) > 1 else last, json_path="/data/stats-fx.json"))
    bs.write_text("/stats/fx/index.md", bs.md_doc("Euro exchange rates today (ECB reference rates)", intro,
                  ["| Code | Currency | 1 EUR = | vs prev. day | vs 5 days ago | Page |", "|---|---|---|---|---|---|"] + mdrows + XM, BASE_URL + "/stats/fx/", upd, upstream="European Central Bank euro reference rates: reuse with source attribution"))
    return {"currencies": len(ccy), "last": last, "cross": nx}
