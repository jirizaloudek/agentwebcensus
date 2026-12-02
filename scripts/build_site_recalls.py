"""/recalls/vehicles/: US vehicle safety recalls by make, model, model year (NHTSA; data/stats/recalls.json, scripts/fetch_recalls.py).
Index + one page per make + one page per make/model/year (+ .md twins, JSON per make at /data/recalls/<make>.json)."""
import json, re, os
from sitelib import *
import build_site_stats as bs

UP = "NHTSA: US government public domain"
LIC = "Data: National Highway Traffic Safety Administration (NHTSA), US government work in the public domain; compiled from the NHTSA recalls API."
VIN = "Recalls depend on the exact vehicle: check your VIN at nhtsa.gov/recalls."
NH = "https://www.nhtsa.gov/recalls"


def mname(m):
    return " ".join(w if (len(w) <= 3 or any(c.isdigit() for c in w)) else w.title() for w in m.split())


def dtxt(s):
    return bs.period_h(s) if s else "unknown date"


def build(upd, day):
    D = json.load(open("data/stats/recalls.json"))
    camp, combos = D["camp"], D["combos"]
    gen = D["generated"][:10]
    makes = {}   # make -> {slug, models:{mslug:{name, years:{y:(key, combo)}}}}
    for k, v in combos.items():
        if not v["c"]: continue
        m, mod, y = k.split("|")
        ms = bs.slugify(m)
        M = makes.setdefault(ms, {"name": m, "models": {}})
        S = M["models"].setdefault(bs.slugify(mod), {"name": mod, "years": {}})
        S["years"][int(y)] = v
    os.makedirs(OUT + "/data/recalls", exist_ok=True)
    n = 0
    allc = {}  # campaign -> set of (make, model, year)
    for ms, M in makes.items():
        for s, S in M["models"].items():
            for y, v in S["years"].items():
                for c in v["r"]: allc.setdefault(c, []).append((M["name"], S["name"], y, ms, s))
    for ms, M in sorted(makes.items()):
        mk = M["name"]
        base = f"/recalls/vehicles/{ms}/"
        years = sorted({y for S in M["models"].values() for y in S["years"]})
        nc = len({c for S in M["models"].values() for v in S["years"].values() for c in v["r"]})
        ncombo = sum(len(S["years"]) for S in M["models"].values())
        # JSON per make
        used = {c for S in M["models"].values() for v in S["years"].values() for c in v["r"]}
        js = {"make": mk, "source": "NHTSA recalls API (api.nhtsa.gov), US government public domain", "source_url": NH, "generated": D["generated"],
              "note": "Campaign fields: d report date, c component, s summary (truncated), q consequence, m remedy (truncated), p park it, o park outside, a over-the-air update",
              "campaigns": {c: camp[c] for c in sorted(used)},
              "vehicles": [{"model": S["name"], "year": y, "checked": v["c"], "campaigns": v["r"]} for s, S in sorted(M["models"].items()) for y, v in sorted(S["years"].items())]}
        json.dump(js, open(f"{OUT}/data/recalls/{ms}.json", "w"), separators=(",", ":"))
        # model pages
        for s, S in sorted(M["models"].items()):
            mn = mname(S["name"])
            for y, v in sorted(S["years"].items()):
                path = f"{base}{s}/{y}/"
                rs = [(c, camp[c]) for c in v["r"]]
                N = len(rs)
                park = [c for c, x in rs if x.get("p")]
                h1 = f"{y} {mk} {mn} recalls: {N} NHTSA campaign{'s' if N != 1 else ''} (checked {dtxt(v['c'])})"
                if N:
                    lead = (f"NHTSA lists {N} safety recall campaign{'s' if N != 1 else ''} for the {y} {mk} {mn} as of {dtxt(v['c'])}"
                            f"{', including ' + str(len(park)) + ' with a do-not-drive (park it) warning' if park else ''}. Latest report: {dtxt(rs[0][1]['d'])} ({rs[0][0]}, {rs[0][1]['c'].split(':')[0].title()}).")
                else:
                    lead = f"No NHTSA recall campaigns found for the {y} {mk} {mn} as of {dtxt(v['c'])}. NHTSA lists this model year for recalls. {VIN}"
                ev = []
                md = []
                for i, (c, x) in enumerate(rs):
                    flags = ("PARK IT: do not drive until repaired. " if x.get("p") else "") + ("Park outside: fire risk. " if x.get("o") else "") + ("Over-the-air update available. " if x.get("a") else "")
                    if i >= 8 and not x.get("p"):  # keep very long lists compact; full text is in the Markdown twin and the JSON
                        ev.append(f'<p><b>{e(c)}</b> · {e(dtxt(x["d"]))} · {e(x["c"].title())}: {e(x["s"][:180])}…</p>')
                    else:
                      ev.append(f'<h3>{e(c)} · {e(dtxt(x["d"]))}</h3><p class="meta">Component: {e(x["c"].title())}</p>'
                              + (f'<p><b style="color:#c0392b">{e(flags)}</b></p>' if flags else "")
                              + f'<p>{e(x["s"])}</p><p><b>Consequence:</b> {e(x["q"])}</p><p><b>Remedy:</b> {e(x["m"])}</p>')
                    md.append(f"### {c} ({x['d']})\n\nComponent: {x['c']}\n\n" + (f"**{flags.strip()}**\n\n" if flags else "") + f"{x['s']}\n\nConsequence: {x['q']}\n\nRemedy: {x['m']}\n")
                body = (f"<h1>{e(h1)}</h1><p>{e(lead)}</p>" + (f'<p><b style="color:#c0392b">Park-it warning: {len(park)} campaign{"s" if len(park) != 1 else ""} advise not driving the vehicle until repaired.</b></p>' if park else "")
                        + f'<p class="cite">{e(VIN)} <a href="{NH}">NHTSA recalls</a></p>'
                        + ("<h2>Recall campaigns</h2>" + "".join(ev) if ev else "")
                        + f'<p><a href="{base}">All {e(mk)} models and years</a> · <a href="/recalls/vehicles/">US vehicle recalls</a> · <a href="{path}index.md">Markdown</a> · <a href="/data/recalls/{ms}.json">JSON ({e(mk)})</a> · {e(LIC)} Summaries are truncated; full text at NHTSA.</p>')
                page(path, h1, lead[:300], body, upd)
                bs.write_text(path + "index.md", bs.md_doc(h1, lead, ([f"{VIN} ({NH})", "", "## Recall campaigns", ""] + md) if md else [VIN + f" ({NH})"], BASE_URL + path, upd, upstream=UP) + f"\n{LIC}\n")
                n += 1
        # make page
        rows = []
        for s, S in sorted(M["models"].items(), key=lambda kv: kv[1]["name"]):
            cells = [f'<a href="{s}/{y}/">{len(S["years"][y]["r"])}</a>' if y in S["years"] else "·" for y in years]
            rows.append([mname(S["name"])] + cells)
        tot = sum(len(S["years"][y]["r"]) for S in M["models"].values() for y in S["years"])
        top = sorted(((len(v["r"]), mname(S["name"]), y, s) for s, S in M["models"].items() for y, v in S["years"].items()), reverse=True)[:5]
        lead = (f"NHTSA lists {nc:,} distinct safety recall campaigns across {ncombo:,} {mk} model-year combinations ({years[0]}–{years[-1]}) as of {dtxt(gen)}. "
                f"Most campaigns: " + "; ".join(f"{y} {t[1]} ({t[0]})" for t in top for y in [t[2]]) + ".")
        title = f"{mk} recalls by model and year ({years[0]}–{years[-1]}): {nc:,} NHTSA campaigns"
        body = (f"<h1>{e(title)}</h1><p>{e(lead)}</p><p>Numbers in the grid are NHTSA recall campaigns per model year (a campaign can affect several models and years, so columns are not additive). Select a number for details.</p>"
                + table(["Model"] + [str(y) for y in years], rows, num_cols=tuple(range(1, len(years) + 1)))
                + f'<p><a href="/recalls/vehicles/">All makes</a> · <a href="{base}index.md">Markdown</a> · <a href="/data/recalls/{ms}.json">JSON</a> · {e(VIN)} {e(LIC)}</p>')
        page(base, title, lead[:300], body, upd)
        bs.write_text(base + "index.md", bs.md_doc(title, lead, ["| Model | " + " | ".join(map(str, years)) + " |", "|---|" + "---|" * len(years)] +
                      [f"| [{r[0]}]({BASE_URL}{base}{s}/) | " + " | ".join(re.sub(r"<[^>]+>", "", c) for c in r[1:]) + " |" for r, s in zip(rows, [k for k, _ in sorted(M["models"].items(), key=lambda kv: kv[1]["name"])])] +
                      ["", f"Per-vehicle pages: {BASE_URL}{base}<model>/<year>/. {VIN}"], BASE_URL + base, upd, upstream=UP) + f"\n{LIC}\n")
        n += 1
        M["nc"], M["ncombo"], M["tot"] = nc, ncombo, tot
    # index
    latest = sorted(allc, key=lambda c: camp[c]["d"], reverse=True)[:50]
    lrows, lmd = [], []
    for c in latest:
        x = camp[c]; vs = allc[c]
        mk_ = sorted({v[0] for v in vs})
        first = sorted(vs, key=lambda v: -v[2])[0]
        lab = f"{first[2]} {first[0]} {mname(first[1])}" + (f" (+{len(vs) - 1} more)" if len(vs) > 1 else "")
        link = f'<a href="/recalls/vehicles/{first[3]}/{first[4]}/{first[2]}/">{e(lab)}</a>'
        flag = " · PARK IT" if x.get("p") else ""
        lrows.append([e(c), dtxt(x["d"]), link, x["c"].split(":")[0].title() + flag])
        lmd.append(f"| {c} | {x['d']} | [{lab}]({BASE_URL}/recalls/vehicles/{first[3]}/{first[4]}/{first[2]}/) | {x['c'].split(':')[0].title()}{flag} |")
    ncamp = len(allc); nm = sum(len(M["models"]) for M in makes.values()); ncombo = sum(M["ncombo"] for M in makes.values())
    lead = (f"US vehicle safety recalls from NHTSA for {len(makes)} makes, {nm:,} models and {ncombo:,} model-year combinations: {ncamp:,} distinct recall campaigns. "
            f"Data refreshed on a rolling basis; latest report date in the data: {dtxt(camp[latest[0]]['d'])}. Data checked {dtxt(gen)}.")
    mrows = [[f'<a href="/recalls/vehicles/{ms}/">{e(M["name"])}</a>', M["nc"], len(M["models"]), M["ncombo"]] for ms, M in sorted(makes.items())]
    js = ("<script>(function(){var q=document.getElementById('q'),t=document.getElementById('mk');if(!q||!t)return;q.addEventListener('input',function(){var v=q.value.toLowerCase();"
          "t.querySelectorAll('tbody tr').forEach(function(r){r.style.display=r.textContent.toLowerCase().indexOf(v)<0?'none':''})})})();</script>")
    body = (f"<h1>US vehicle safety recalls by make, model and year (NHTSA)</h1><p>{e(lead)}</p><p class=\"cite\">{e(VIN)} <a href=\"{NH}\">NHTSA recalls</a></p>"
            + '<p><label>Search make: <input id="q" type="search" placeholder="e.g. Toyota" autocomplete="off"></label></p><div id="mk">'
            + table(["Make", "Campaigns", "Models", "Model years"], mrows, num_cols=(1, 2, 3)) + "</div>" + js
            + "<h2>Latest 50 recall campaigns</h2>" + table(["Campaign", "Reported", "Vehicle", "Component"], lrows)
            + f'<p><a href="/recalls/vehicles/index.md">Markdown</a> · {e(LIC)} Model years {min(y for M in makes.values() for S in M["models"].values() for y in S["years"])}–{max(y for M in makes.values() for S in M["models"].values() for y in S["years"])}, the most common US makes only.</p>')
    page("/recalls/vehicles/", "US vehicle recalls by make, model and year (NHTSA)", lead[:300], body, upd)
    bs.write_text("/recalls/vehicles/index.md", bs.md_doc("US vehicle safety recalls by make, model and year (NHTSA)", lead,
                  ["| Make | Campaigns | Models | Model years |", "|---|---|---|---|"] + [f"| [{M['name']}]({BASE_URL}/recalls/vehicles/{ms}/) | {M['nc']} | {len(M['models'])} | {M['ncombo']} |" for ms, M in sorted(makes.items())] +
                  ["", "## Latest 50 recall campaigns", "", "| Campaign | Reported | Vehicle | Component |", "|---|---|---|---|"] + lmd + ["", VIN + f" ({NH})"], BASE_URL + "/recalls/vehicles/", upd, upstream=UP) + f"\n{LIC}\n")
    return {"pages": n + 1, "makes": len(makes), "combos": ncombo, "campaigns": ncamp}
