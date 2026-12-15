"""/stats/drought/, /stats/drought/<state>/ (paginated), /stats/drought/<state>/<county>/: "Is <County>, <ST> in drought?" from the U.S. Drought Monitor
(data/stats/drought.json, scripts/fetch_drought.py; free use with credit to NDMC). Deterministic: HTML depends only on the data file.
Values are CUMULATIVE percent of area: D1 = share of the area in D1 or worse, etc."""
import json, os, re, shutil, unicodedata
from sitelib import *

DATA = "data/stats/drought.json"
CAT = ["D0", "D1", "D2", "D3", "D4"]
NAME = {0: "abnormally dry (D0)", 1: "moderate drought (D1)", 2: "severe drought (D2)", 3: "extreme drought (D3)", 4: "exceptional drought (D4)"}
PAGE = 50


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("&", "and").replace("'", "").replace(".", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def sz(x):
    """Signed integer without a minus sign for values that round to zero."""
    t = f"{x:+.0f}"
    return "0" if float(t) == 0 else t


def pc(v):
    if v is None: return "–"
    if v == 0: return "0%"
    if v < 1: return "<1%"
    if v > 99 and v < 100: return ">99%"
    return f"{v:.0f}%"


def worst(w):
    for i in (4, 3, 2, 1, 0):
        if w[i] > 0: return i
    return None


def worst_label(w):
    i = worst(w)
    return "None" if i is None else CAT[i]


def sentence(place, w, w4, date, old_date):
    """Dated direct answer. place e.g. 'Los Angeles County, CA'. w = [D0..D4] of the latest map; w4 = same, 4 weeks earlier (or None)."""
    d0, d1, d2, d3, d4 = w
    if d1 <= 0:
        s = (f"No: on the U.S. Drought Monitor map of {date}, no part of {place} was in drought (D1 or worse)"
             + (f"; {pc(d0)} was abnormally dry (D0)." if d0 > 0 else " and none of it was abnormally dry."))
    else:
        lead = "Yes" if d1 >= 50 else "Partly"
        s = f"{lead}: on the U.S. Drought Monitor map of {date}, {pc(d1)} of {place} was in drought (D1 or worse)"
        sev = [(i, w[i]) for i in (4, 3, 2) if w[i] > 0]
        if sev:
            i, v = sev[0]
            s += f", including {pc(v)} in {NAME[i].split(' (')[0]} ({CAT[i]}) or worse" if i != 4 else f", including {pc(v)} in exceptional drought (D4)"
        s += "."
    if w4 is not None:
        s += f" Four weeks earlier ({old_date}): {pc(w4[1])}."
    return s


def nice(iso):
    import datetime as _dt
    d = _dt.date.fromisoformat(iso)
    return f"{d.strftime('%b')} {d.day}, {d.year}"


TX_BAN = '<p>Burn bans: see the <a href="https://tfsweb.tamu.edu/Advisories/">Texas A&amp;M Forest Service burn ban map</a> (we do not track burn bans).</p>'


def build(day):
    if not os.path.exists(DATA): return 0
    D = json.load(open(DATA)); gen = D["generated"]; dates = D["dates"]; C = D["counties"]; S = D["states"]; n = 0
    os.makedirs(OUT + "/data", exist_ok=True)
    shutil.copyfile(DATA, OUT + "/data/stats-drought.json")
    mapd = dates[0]; i4 = 4 if len(dates) > 4 else None; i12 = 12 if len(dates) > 12 else None
    d4s = dates[i4] if i4 else None
    attr = D["attribution"]
    srcline = (f'Source: <a href="{e(D["source_url"])}">{e(D["source"])}</a>, <a href="{e(D["licence_url"])}">usage terms</a>; '
               f'republished by {SITE_NAME} on {gen} (AI-generated pages, see <a href="/about/">about</a>).')
    cite = f'{e(attr)} Processed by {SITE_NAME}, {BASE_URL}/stats/drought/ (map of {mapd}).'
    NOTE = ("Percentages are the share of the area in each drought category and are cumulative: &ldquo;in drought&rdquo; = D1 or worse (moderate, severe, extreme, exceptional); "
            "D0 (abnormally dry) is a watch category and not counted as drought. Maps are weekly, dated Tuesday and published Thursday; county values are estimated by "
            "overlaying the map on county boundaries and are not a forecast or a water-restriction notice.")
    # slugs
    sslug = {k: slug(v["name"]) for k, v in S.items()}
    cslug, used = {}, {}
    for fp in sorted(C):
        c = C[fp]; base = slug(c["n"]) or fp
        if (c["s"], base) in used: base = f"{base}-{fp}"
        used[(c["s"], base)] = fp; cslug[fp] = base
    def cp(fp): return f"/stats/drought/{sslug[C[fp]['s']]}/{cslug[fp]}/"
    def sp(st, i=0): return f"/stats/drought/{sslug[st]}/" + ("" if i == 0 else f"page/{i + 1}/")
    bys = {}
    for fp, c in C.items():
        if c["s"] in S: bys.setdefault(c["s"], []).append(fp)
    key = lambda fp: (-C[fp]["w"][0][1], -C[fp]["w"][0][2], -C[fp]["w"][0][3], -C[fp]["w"][0][4], C[fp]["n"], fp)
    for st in bys: bys[st].sort(key=key)
    # compact file for the MCP worker: fips -> [county, ST, D0+, D1+, D2+, D3+, D4+, D1+ 4 weeks ago, page]
    lite = {"map_date": mapd, "d4_date": d4s, "states": {k: v["name"] for k, v in S.items()},
            "counties": {fp: [c["n"], c["s"]] + list(c["w"][0] or [None] * 5) + [(c["w"][i4] or [None, None])[1] if i4 else None, cp(fp)]
                         for fp, c in C.items() if c["s"] in S and c["w"] and c["w"][0]}}
    json.dump(lite, open(OUT + "/data/stats-drought-lite.json", "w"), separators=(",", ":"))

    # ---- county pages ----
    for fp, c in sorted(C.items()):
        st = c["s"]
        if st not in S: continue
        name, w = c["n"], c["w"]; cur = w[0]; place = f"{name}, {st}"; sname = S[st]["name"]
        w4 = w[i4] if i4 else None; w12 = w[i12] if i12 else None
        first = sentence(place, cur, w4, mapd, d4s)
        ch = f"{sz(cur[1] - w4[1])} pts" if w4 else "n/a"
        kp = [(worst_label(cur), f"Worst category present ({mapd})"), (pc(cur[1]), "In drought (D1 or worse)"), (pc(cur[0]), "Dry or worse (D0+)"), (ch, f"Change in D1+ vs {d4s}" if d4s else "Change vs 4 weeks")]
        rows = [[dates[i], pc(x[0]), pc(x[1]), pc(x[2]), pc(x[3]), pc(x[4])] if x else [dates[i], "–", "–", "–", "–", "–"] for i, x in enumerate(w)]
        tbl = table(["Map date", "D0+ dry", "D1+ drought", "D2+ severe", "D3+ extreme", "D4 exceptional"], rows, num_cols=(1, 2, 3, 4, 5))
        trend = ""
        if w4 and w12:
            trend = (f"<p>Share in drought (D1+): {pc(cur[1])} now, {pc(w4[1])} on {e(dates[i4])}, {pc(w12[1])} on {e(dates[i12])}.</p>")
        sa = S[st]["w"][0]
        near = [f2 for f2 in bys[st] if f2 != fp]
        pos = bys[st].index(fp) + 1
        ties = sum(1 for f2 in bys[st] if f2 != fp and C[f2]["w"][0][1] == cur[1])
        rank_txt = (f"{e(name)} is tied with {ties} other count{'y' if ties == 1 else 'ies'} in {e(sname)} at {pc(cur[1])} in drought (of {len(bys[st])} counties)." if ties
                    else f"{e(name)} ranks {pos} of {len(bys[st])} counties in {e(sname)} by share in drought.")
        nl = "".join(f'<li><a href="{cp(f2)}">{e(C[f2]["n"])}</a>: {pc(C[f2]["w"][0][1])} in drought</li>' for f2 in near[:6]) if cur[1] > 0 else "".join(f'<li><a href="{cp(f2)}">{e(C[f2]["n"])}</a>: {pc(C[f2]["w"][0][1])} in drought</li>' for f2 in near[:6])
        nd_ = nice(mapd)
        title = f"Is {place} in drought? No, 0% on {nd_}" if cur[1] <= 0 else f"Is {place} in drought? {pc(cur[1])} on {nd_}"
        h1 = f"Is {place} in drought? {pc(cur[1])} in drought, {nd_}"
        desc = f"{'No' if cur[1] <= 0 else 'Yes' if cur[1] >= 50 else 'Partly'}: {pc(cur[1])} of {place} is in drought (D1 or worse) on the U.S. Drought Monitor map of {nd_}."
        if w4: desc += f" Four weeks earlier: {pc(w4[1])}."
        wi = worst(cur)
        if wi is not None and wi >= 2 and len(desc) + 25 + len(NAME[wi]) <= 155: desc += f" Worst: {NAME[wi]}."
        links = ('<h2>Official sources</h2><ul class="facts"><li><a href="https://www.drought.gov/current-conditions">Drought.gov current conditions</a></li>'
                 '<li><a href="https://droughtmonitor.unl.edu/">U.S. Drought Monitor map</a></li></ul>' + (TX_BAN if st == "TX" else ""))
        ld = {"@context": "https://schema.org", "@type": "Dataset", "name": f"U.S. Drought Monitor: {name}, {sname} ({st}), weekly drought area, latest map {mapd}",
              "description": first, "dateModified": gen, "temporalCoverage": f"{dates[-1]}/{mapd}", "license": D["licence_url"], "url": BASE_URL + cp(fp),
              "creator": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL}, "isBasedOn": D["source_url"],
              "variableMeasured": ["Percent of area D0-D4 (cumulative)"],
              "spatialCoverage": {"@type": "AdministrativeArea", "name": f"{name}, {sname}", "identifier": fp},
              "distribution": {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": BASE_URL + "/data/stats-drought.json"}}
        body = (f"<h1>{e(h1)}</h1><p>{e(first)}</p>" + kpis(kp) + trend +
                f"<h2>Last {len(dates)} weekly maps</h2>{tbl}<p class=\"meta\">{NOTE}</p>"
                f"<p>{e(sname)} overall: {pc(sa[1])} in drought (D1+), {pc(sa[0])} dry or worse (D0+). "
                f'{rank_txt}</p>'
                f'<p><a href="{sp(st)}">Drought in {e(sname)}, all counties</a> · <a href="/stats/drought/">U.S. drought by state</a> · <a href="/data/stats-drought.json">JSON data</a></p>'
                + (f"<h2>Other counties in {e(sname)}</h2><ul>{nl}</ul>" if near else "") + links +
                cite_box(cite) + f'<p class="meta">{srcline}</p>')
        page(cp(fp), title, meta_desc(desc), body, gen, ld); n += 1

    # ---- state pages (paginated county tables, worst first) ----
    for st, sd in sorted(S.items()):
        ks = bys.get(st, []); sname = sd["name"]; w = sd["w"]; cur = w[0]
        chunks = [ks[i:i + PAGE] for i in range(0, len(ks), PAGE)] or [[]]
        indrought = sum(1 for k in ks if C[k]["w"][0][1] > 0)
        first = sentence(sname, cur, w[i4] if i4 else None, mapd, d4s) + f" {indrought} of {len(ks)} counties had some area in drought."
        wk = [[dates[i], pc(x[0]), pc(x[1]), pc(x[2]), pc(x[3]), pc(x[4])] for i, x in enumerate(w) if x]
        for ci, chunk in enumerate(chunks):
            rows = [[f'<a href="{cp(k)}">{e(C[k]["n"])}</a>', pc(C[k]["w"][0][1]), pc(C[k]["w"][0][2]), pc(C[k]["w"][0][3]), pc(C[k]["w"][0][0]), worst_label(C[k]["w"][0]),
                     (sz(C[k]["w"][0][1] - C[k]["w"][i4][1]) if i4 and C[k]["w"][i4] else "–")] for k in chunk]
            pn = " · ".join((f"<b>{j + 1}</b>" if j == ci else f'<a href="{sp(st, j)}">{j + 1}</a>') for j in range(len(chunks))) if len(chunks) > 1 else ""
            pt = f" (page {ci + 1})" if ci else ""
            title = f"Drought in {sname}: {pc(cur[1])} in drought" + (f" (page {ci + 1})" if ci else "")
            hdr = ["County", "D1+ drought", "D2+ severe", "D3+ extreme", "D0+ dry", "Worst", f"Δ D1+ pts vs {d4s}" if d4s else "Δ"]
            ld = ({"@context": "https://schema.org", "@type": "Dataset", "name": f"U.S. Drought Monitor: {sname}, weekly drought area by county, latest map {mapd}", "description": first, "dateModified": gen,
                   "temporalCoverage": f"{dates[-1]}/{mapd}", "license": D["licence_url"], "url": BASE_URL + sp(st), "creator": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL},
                   "isBasedOn": D["source_url"], "spatialCoverage": {"@type": "AdministrativeArea", "name": sname},
                   "distribution": {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": BASE_URL + "/data/stats-drought.json"}} if ci == 0 else None)
            body = (f"<h1>Drought in {e(sname)}: which counties are in drought?</h1><p>{e(first)}</p>" +
                    (kpis([(pc(cur[1]), "State area in drought (D1+)"), (pc(cur[0]), "Dry or worse (D0+)"), (f"{indrought} of {len(ks)}", "Counties with any drought"), (worst_label(cur), "Worst category present")]) +
                     f"<h2>{e(sname)} over time</h2>" + table(["Map date", "D0+ dry", "D1+ drought", "D2+ severe", "D3+ extreme", "D4 exceptional"], wk[:6], num_cols=(1, 2, 3, 4, 5)) if ci == 0 else "") +
                    f"<h2>Counties, most drought first{e(pt)}</h2>" + table(hdr, rows, num_cols=(1, 2, 3, 4, 6)) + (f"<p>Pages: {pn}</p>" if pn else "") +
                    f'<p class="meta">{NOTE}</p><p><a href="/stats/drought/">U.S. drought by state</a> · <a href="/data/stats-drought.json">JSON data</a></p>' + cite_box(cite) + f'<p class="meta">{srcline}</p>')
            page(sp(st, ci), title, meta_desc(first), body, gen, ld); n += 1

    # ---- national index ----
    cnt = len(C)
    nd = sum(1 for c in C.values() if c["w"][0][1] > 0)
    first = (f"On the U.S. Drought Monitor map of {mapd}, {nd:,} of {cnt:,} U.S. counties (and county equivalents) had some area in drought (D1 or worse). "
             f"{sum(1 for c in C.values() if c['w'][0][1] >= 50):,} had at least half of their area in drought. Look up your county below.")
    srows = [[f'<a href="{sp(st)}">{e(sd["name"])}</a>', pc(sd["w"][0][1]), pc(sd["w"][0][2]), pc(sd["w"][0][3]), pc(sd["w"][0][0]),
              (sz(sd["w"][0][1] - sd["w"][i4][1]) if i4 and sd["w"][i4] else "–")] for st, sd in sorted(S.items(), key=lambda kv: (-kv[1]["w"][0][1], kv[1]["name"]))]
    top = sorted(C, key=key)[:25]
    trows = [[f'<a href="{cp(k)}">{e(C[k]["n"])}, {e(C[k]["s"])}</a>', pc(C[k]["w"][0][1]), pc(C[k]["w"][0][2]), pc(C[k]["w"][0][3]), pc(C[k]["w"][0][4])] for k in top]
    title = f"Is my county in drought? U.S. map of {nice(mapd)}"
    body = (f"<h1>Is my county in drought? U.S. drought by state and county</h1><p>{e(first)}</p>" +
            "<h2>States, most drought first</h2>" + table(["State", "D1+ drought", "D2+ severe", "D3+ extreme", "D0+ dry", f"Δ D1+ pts vs {d4s}" if d4s else "Δ"], srows, num_cols=(1, 2, 3, 4, 5)) +
            "<h2>Counties with the most area in drought</h2>" + table(["County", "D1+ drought", "D2+ severe", "D3+ extreme", "D4 exceptional"], trows, num_cols=(1, 2, 3, 4)) +
            f'<p class="meta">{NOTE}</p><p><a href="/data/stats-drought.json">JSON data</a> · <a href="/stats/">All economy and data pages</a></p>' + cite_box(cite) + f'<p class="meta">{srcline}</p>')
    page("/stats/drought/", title, meta_desc(first), body, gen,
         {"@context": "https://schema.org", "@type": "Dataset", "name": f"U.S. Drought Monitor by state and county, latest map {mapd}", "description": first, "dateModified": gen,
          "temporalCoverage": f"{dates[-1]}/{mapd}", "license": D["licence_url"], "url": BASE_URL + "/stats/drought/", "creator": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL},
          "isBasedOn": D["source_url"], "distribution": {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": BASE_URL + "/data/stats-drought.json"}}); n += 1
    return n
