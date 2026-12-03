"""US mortgage rates (/stats/mortgage-rates/) and state unemployment (/stats/us-states/...) from data/stats/us_extra.json (scripts/fetch_us_extra.py)."""
import json, os, datetime as dt
from sitelib import *
import build_site_stats as bs

SRC_M = "Freddie Mac Primary Mortgage Market Survey (PMMS)"
SRC_U = "U.S. Bureau of Labor Statistics (LAUS) via FRED, public domain"

def line(pts, title, unit="%"):
    """pts [(label, value)] -> simple deterministic SVG line chart"""
    if len(pts) < 2: return ""
    w, h, pl, pb = 900, 230, 44, 26
    vs = [p[1] for p in pts]; lo, hi = min(vs), max(vs); rng = (hi - lo) or 1
    X = lambda i: pl + (w - pl - 6) * i / (len(pts) - 1)
    Y = lambda v: 14 + (h - pb - 20) * (hi - v) / rng
    path = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, (_, v) in enumerate(pts))
    return (f'<figure><svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{e(title)}"><line class="ax" x1="{pl}" y1="{Y(lo):.1f}" x2="{w}" y2="{Y(lo):.1f}"/>'
            f'<text x="0" y="16">{hi:.2f}{unit}</text><text x="0" y="{Y(lo):.0f}">{lo:.2f}{unit}</text>'
            f'<polyline fill="none" stroke="var(--bar)" stroke-width="2" points="{path}"/>'
            f'<text x="{pl}" y="{h - 6}">{e(pts[0][0])}</text><text x="{w - 80}" y="{h - 6}">{e(pts[-1][0])}</text></svg><figcaption class="meta">{e(title)}</figcaption></figure>')

def ago(obs, d, days):
    t = dt.date.fromisoformat(d) - dt.timedelta(days=days)
    best = min(obs, key=lambda o: abs((dt.date.fromisoformat(o[0]) - t).days))
    return best if abs((dt.date.fromisoformat(best[0]) - t).days) <= 5 else None

def sg(x, p=1, u=" pp"):
    s = f"{x:+.{p}f}"
    return ("0.0" + u if float(s) == 0 else s.replace("-", "−") + u)

def gap(d, pd):
    """True if pd (YYYY-MM) is not the calendar month before d."""
    y, m = int(d[:4]), int(d[5:7])
    return pd != (f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}")

def mortgage(D, upd):
    M = D.get("mortgage")
    if not M: return 0
    o = M["obs"]; d, r30, r15 = o[-1]; p = o[-2]; y = ago(o, d, 364)
    dh = bs.period_h(d)
    last52 = [x for x in o if x[0] > (dt.date.fromisoformat(d) - dt.timedelta(days=365)).isoformat()]
    hi = max(last52, key=lambda x: x[1]); lo = min(last52, key=lambda x: x[1])
    intro = (f"The average US 30-year fixed mortgage rate was {r30:.2f}% in the week of {dh}, {'down' if r30 < p[1] else 'up' if r30 > p[1] else 'unchanged'} "
             f"{'' if r30 == p[1] else f'{abs(r30 - p[1]):.2f} percentage points '}from {p[1]:.2f}% a week earlier"
             + (f" and {sg(r30 - y[1], 2, ' pp')} versus a year earlier ({y[1]:.2f}%)" if y else "") + f", according to the Freddie Mac Primary Mortgage Market Survey. "
             f"The 15-year fixed rate was {r15:.2f}% ({sg(r15 - p[2], 2, ' pp')} week on week). Freddie Mac publishes the survey every Thursday; the figure is dated by the week it covers.")
    extra = f" Over the last 52 weeks the 30-year rate ranged from {lo[1]:.2f}% ({bs.period_h(lo[0])}) to {hi[1]:.2f}% ({bs.period_h(hi[0])})."
    sp = ""
    try:
        R = json.load(open("data/stats/rates.json"))["series"]["ust10y"]["obs"]
        t = [x for x in R if x[0] <= d]
        if t: sp = f" The 30-year mortgage rate was {r30 - t[-1][1]:.2f} percentage points above the 10-year US Treasury yield ({t[-1][1]:.2f}% on {bs.period_h(t[-1][0])})."
    except Exception: pass
    pts = [(bs.period_h(x[0]), x[1]) for x in o[-104:]]
    pts15 = [(bs.period_h(x[0]), x[2]) for x in o[-104:] if x[2] is not None]
    last12 = o[-12:][::-1]
    rows = [[bs.period_h(x[0]), f"{x[1]:.2f}%", "" if x[2] is None else f"{x[2]:.2f}%"] for x in last12]
    kp = kpis([(f"{r30:.2f}%", f"30-year fixed, week of {dh}"), (f"{r15:.2f}%", "15-year fixed"), (sg(r30 - p[1], 2), "30-year, week on week")]) if True else ""
    body = (f"<h1>US mortgage rates today (30-year and 15-year fixed, week of {e(dh)})</h1><p>{e(intro + extra + sp)}</p>" + kp +
            "<h2>30-year fixed, last two years</h2>" + line(pts, "30-year fixed mortgage rate, weekly, last 104 weeks") +
            "<h2>15-year fixed, last two years</h2>" + line(pts15, "15-year fixed mortgage rate, weekly, last 104 weeks") +
            "<h2>Last 12 weeks</h2>" + table(["Week", "30-year fixed", "15-year fixed"], rows, num_cols=(1, 2)) +
            f'<p>Source: {e(SRC_M)}, <a href="{M["source_url"]}">freddiemac.com/pmms</a>; used with attribution as permitted on the PMMS page. Rates are weekly averages of '
            'loan rates reported to Freddie Mac and exclude points and fees. Context: <a href="/stats/rates/">SOFR, €STR and US Treasury yields</a> · '
            'Machine-readable: <a href="/data/stats-us-extra.json">/data/stats-us-extra.json</a> · Markdown: <a href="/stats/mortgage-rates/index.md">index.md</a>. Not financial advice.</p>')
    title = f"US mortgage rates today: 30-year {r30:.2f}%, 15-year {r15:.2f}% (week of {dh})"
    page("/stats/mortgage-rates/", title, intro[:300], body, upd)
    md = ["| Week | 30-year fixed | 15-year fixed |", "|---|---|---|"] + [f"| {x[0]} | {x[1]:.2f}% | {'' if x[2] is None else format(x[2], '.2f') + '%'} |" for x in last12]
    bs.write_text("/stats/mortgage-rates/index.md", bs.md_doc("US mortgage rates today (30-year and 15-year fixed)", intro + extra + sp, md,
                  BASE_URL + "/stats/mortgage-rates/", upd, upstream="Freddie Mac PMMS: use with proper attribution"))
    return 1

def unemployment(D, upd):
    U = D.get("unemployment", {})
    nat = U.get("US"); S = {k: v for k, v in U.items() if k != "US" and len(v["obs"]) >= 14}
    if not S: return 0
    cm = max(v["obs"][-1][0] for v in S.values())
    S = {k: v for k, v in S.items() if v["obs"][-1][0] == cm}  # same month only, for comparable ranking
    order = sorted(S, key=lambda k: (-S[k]["obs"][-1][1], S[k]["name"]))
    rank = {k: i + 1 for i, k in enumerate(order)}
    slug = {k: bs.slugify(S[k]["name"]) for k in S}
    def chg(obs):
        d, v = obs[-1]; pm = obs[-2][1]
        y = next((x[1] for x in obs if x[0] == f"{int(d[:4]) - 1}{d[4:]}"), None)
        return d, v, v - pm, (None if y is None else v - y)
    def mlab(obs):  # label for the month-on-month comparison
        return f"vs {bs.period_h(obs[-2][0])}" if gap(obs[-1][0], obs[-2][0]) else "vs previous month"
    natv = chg(nat["obs"]) if nat and nat["obs"][-1][0] == cm else None
    n = 0; mh = bs.period_h(cm)
    rows, md = [], []
    for k in order:
        d, v, m, y = chg(S[k]["obs"])
        rows.append([f'<a href="/stats/us-states/{slug[k]}/unemployment/">{e(S[k]["name"])}</a>', f"{v:.1f}%", str(rank[k]), sg(m, 1), "n/a" if y is None else sg(y, 1)])
        md.append(f"| {S[k]['name']} | {v:.1f}% | {rank[k]} | {sg(m, 1)} | {'n/a' if y is None else sg(y, 1)} |")
    nt = f" The national rate was {natv[1]:.1f}%." if natv else ""
    top, bot = order[0], order[-1]
    intro = (f"State unemployment rates for {mh} (seasonally adjusted, BLS Local Area Unemployment Statistics): {S[bot]['name']} had the lowest rate at {S[bot]['obs'][-1][1]:.1f}% and "
             f"{S[top]['name']} the highest at {S[top]['obs'][-1][1]:.1f}% among the 50 states and DC.{nt} Table sorted from highest to lowest; changes in percentage points.")
    hdr = ["State", "Rate", "Rank (1 = highest)", mlab(S[order[0]]["obs"]), "vs year earlier"]
    fn = ""
    if any(chg(S[k]["obs"])[3] is None for k in order):
        fn = '<p class="meta">n/a: no value for the same month a year earlier. October 2025 was not published by BLS (federal government shutdown).</p>'
    body = (f"<h1>US state unemployment rates ({e(mh)})</h1><p>{e(intro)}</p>" + table(hdr, rows, num_cols=(1, 2, 3, 4)) + fn +
            f'<p>Source: {e(SRC_U)}. National context: <a href="/stats/united-states/unemployment/">United States unemployment</a> · <a href="/stats/mortgage-rates/">US mortgage rates</a> · '
            'Machine-readable: <a href="/data/stats-us-extra.json">/data/stats-us-extra.json</a> · Markdown: <a href="/stats/us-states/index.md">index.md</a>. State estimates are model-based and revised annually.</p>')
    page("/stats/us-states/", f"US state unemployment rates, {mh} (all 50 states and DC)", intro[:300], body, upd)
    bs.write_text("/stats/us-states/index.md", bs.md_doc(f"US state unemployment rates ({mh})", intro, ["| State | Rate | Rank | m/m | y/y |", "|---|---|---|---|---|"] + md + (["", "n/a: no value for the same month a year earlier. October 2025 was not published by BLS (federal government shutdown)."] if fn else []),
                  BASE_URL + "/stats/us-states/", upd, upstream="BLS LAUS via FRED: public domain"))
    n += 1
    for k in order:
        o = S[k]["obs"]; d, v, m, y = chg(o); nm = S[k]["name"]
        dirn = "unchanged" if m == 0 else ("down" if m < 0 else "up")
        first = (f"The unemployment rate in {nm} was {v:.1f}% in {mh} (seasonally adjusted), {dirn}{'' if m == 0 else f' {abs(m):.1f} percentage points'} from {bs.period_h(o[-2][0]) if gap(d, o[-2][0]) else 'the previous month'}"
                 + (f" and {sg(y, 1, ' pp')} versus {bs.period_h(f'{int(d[:4]) - 1}{d[4:]}')}" if y is not None else "") +
                 f". {nm} ranks {rank[k]} of {len(order)} (1 = highest unemployment among the 50 states and DC)." + nt)
        l13 = o[-13:][::-1]; prev = {o[i][0]: o[i - 1][1] for i in range(1, len(o))}; pdate = {o[i][0]: o[i - 1][0] for i in range(1, len(o))}
        trs = [[bs.period_h(x[0]), f"{x[1]:.1f}%", (sg(x[1] - prev[x[0]], 1) + (f" (vs {bs.period_h(pdate[x[0]])})" if gap(x[0], pdate[x[0]]) else "")) if x[0] in prev else ""] for x in l13]
        pg = f"/stats/us-states/{slug[k]}/unemployment/"
        body = (f"<h1>{e(nm)} unemployment rate ({e(mh)})</h1><p>{e(first)}</p>" + kpis([(f"{v:.1f}%", f"{nm}, {mh}"), (f"{natv[1]:.1f}%" if natv else "–", "United States")]) +
                bs.chart(o[-36:], f"{nm} unemployment rate, last 36 months", "%") +
                "<h2>Last 13 months</h2>" + table(["Month", "Rate", "vs previous month"], trs, num_cols=(1, 2)) +
                f'<p>Source: {e(SRC_U)} (series {S[k]["series"]}). All states: <a href="/stats/us-states/">/stats/us-states/</a> · '
                '<a href="/stats/united-states/unemployment/">US national unemployment</a>. State estimates are model-based and revised annually.</p>')
        page(pg, f"{nm} unemployment rate, {mh}: {v:.1f}%", first[:300], body, upd)
        bs.write_text(pg + "index.md", bs.md_doc(f"{nm} unemployment rate ({mh})", first,
                      ["| Month | Rate | vs previous month |", "|---|---|---|"] + [f"| {r[0]} | {r[1]} | {r[2]} |" for r in trs],
                      BASE_URL + pg, upd, upstream="BLS LAUS via FRED: public domain"))
        n += 1
    return n

def lite(D):
    """compact file for the MCP worker: last 8 weeks of PMMS + latest unemployment per state (+ US)"""
    def one(v, page):
        o = v["obs"]; d, r = o[-1]; pm = o[-2]
        y = next((x[1] for x in o if x[0] == f"{int(d[:4]) - 1}{d[4:]}"), None)
        return [v["name"], d, r, round(r - pm[1], 1), pm[0], None if y is None else round(r - y, 1), page]
    U = D.get("unemployment", {})
    st = {k: one(v, f"{BASE_URL}/stats/us-states/{bs.slugify(v['name'])}/unemployment/") for k, v in U.items() if k != "US" and len(v["obs"]) >= 14}
    M = D.get("mortgage") or {"obs": []}
    return {"generated": D.get("generated"), "mortgage": {"source": M.get("source"), "source_url": M.get("source_url"), "page": BASE_URL + "/stats/mortgage-rates/", "obs": M["obs"][-8:]},
            "us": one(U["US"], BASE_URL + "/stats/united-states/unemployment/") if "US" in U else None, "states": st, "states_page": BASE_URL + "/stats/us-states/"}

def build(upd, day):
    D = json.load(open("data/stats/us_extra.json"))
    os.makedirs(OUT + "/data", exist_ok=True)
    json.dump(D, open(OUT + "/data/stats-us-extra.json", "w"), separators=(",", ":"))
    json.dump(lite(D), open(OUT + "/data/stats-us-extra-lite.json", "w"), separators=(",", ":"))
    return mortgage(D, upd) + unemployment(D, upd)

if __name__ == "__main__":
    print(build(dt.date.today().isoformat(), dt.date.today().isoformat()), "pages")
