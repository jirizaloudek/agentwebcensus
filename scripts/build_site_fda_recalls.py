"""/recalls/fda/: US FDA drug and food recalls (enforcement reports via openFDA, CC0; data/stats/fda_recalls.json, scripts/fetch_fda_recalls.py).
Index + one page per recall + one page per recalling firm + A-Z firm list pages + /data/stats-fda-recalls.json. Deterministic: no build timestamps in HTML."""
import json, os, re, shutil, datetime as dt
from sitelib import *

FDA = "https://www.accessdata.fda.gov/scripts/ires/index.cfm"
LIC = "Data: US Food and Drug Administration, enforcement reports via openFDA (CC0 1.0 public domain dedication, open.fda.gov/license)."
NOTE = "Information only. Check the FDA notice and the product lot codes before acting; if you may have an affected product, follow the firm's and the FDA's instructions or ask a pharmacist or doctor."
MAXROWS = 50
PER = 110
CLS = ["Class I", "Class II", "Class III"]
STS = ["Ongoing", "Completed", "Terminated"]


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower().replace("&", "and").replace("'", "")).strip("-")


def short(pd):
    s = re.sub(r"[*\s]+", " ", pd).strip()
    s = re.split(r",|;| - | – |\(", s)[0].strip() or s
    if s.isupper(): s = s.title()
    if len(s) > 80: s = s[:80].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return s or "Product"


def n_(n, w):
    return f"{n} {w}{'' if n == 1 else 's'}"


def build(upd, day):
    D = json.load(open("data/stats/fda_recalls.json"))
    asof = D["fetched"]
    recs = D["recalls"]
    os.makedirs(OUT + "/data", exist_ok=True)
    shutil.copyfile("data/stats/fda_recalls.json", OUT + "/data/stats-fda-recalls.json")
    # firms
    firms, used = {}, set()
    for k in sorted(recs):
        firms.setdefault(recs[k]["f"].lower() or "unknown", []).append(k)
    fslug = {}
    for key in sorted(firms):
        s = slugify(key) or "firm"
        while s in used: s += "-x"
        used.add(s); fslug[key] = s
    order = lambda k: (recs[k]["rd"], k)
    for k in sorted(recs):
        r = recs[k]; key = r["f"].lower() or "unknown"
        path = f"/recalls/fda/{k.lower()}/"
        prod = short(r["pd"]); firm = r["f"] or "an unnamed firm"
        h1 = f"{prod} recall ({r.get('cl') or 'unclassified'}, {r.get('st') or 'status unknown'})"
        when = r["rd"]
        reason = r.get("rs") or "no reason stated"
        lead = (f"On {when} the FDA reported a {r.get('cl') or 'unclassified'} {r['t'].lower()} recall by {firm} of {prod}: {reason.rstrip('.')}. "
                f"Status as of {asof}: {r.get('st') or 'unknown'}.")
        loc = ", ".join(x for x in (r.get("ci"), r.get("s"), r.get("co")) if x)
        facts = [("Recall number", k.upper()), ("Type", r["t"]), ("Classification", r.get("cl")), ("Status", r.get("st")), ("Product", r["pd"]),
                 ("Reason", r.get("rs")), ("Brand", r.get("bn")), ("Generic name", r.get("gn")), ("Quantity", r.get("q")), ("Distribution", r.get("dp")),
                 ("Recall initiated", r.get("id")), ("Reported by FDA", r["rd"]), ("Terminated", r.get("td")), ("Initiated by", r.get("vm")),
                 ("Lot / code info (truncated)", r.get("cd")), ("Firm location", loc)]
        fl = "".join(f"<li><b>{e(a)}:</b> {e(b)}</li>" for a, b in facts if b)
        others = len(firms[key]) - 1
        body = (f"<h1>{e(h1)}</h1><p><b>{e(lead)}</b></p><ul class=\"facts\">{fl}</ul>"
                f'<p>Recalling firm: <a href="/recalls/fda/firm/{fslug[key]}/">{e(firm)}</a> ({n_(others + 1, "recall")} in the last 24 months in this dataset).</p>'
                f'<p>Source: <a href="{FDA}">FDA Enforcement Report</a>, fetched via openFDA {e(asof)}. A recall classification reflects the FDA’s assessment of health risk (Class I most serious) and says nothing about whether a given unit is affected.</p>'
                f"<p><b>{e(NOTE)}</b></p><p><a href=\"/recalls/fda/\">All FDA drug and food recalls</a> · <a href=\"/data/stats-fda-recalls.json\">JSON</a> · {e(LIC)}</p>"
                + cite_box(f"“{e(prod)} recall {e(k.upper())}”, FDA enforcement reports via openFDA, compiled by Agent Web Census (agents.datacensus.org), {BASE_URL}{path}, data fetched {e(asof)}."))
        ld = {"@context": "https://schema.org", "@type": "WebPage", "name": h1, "url": BASE_URL + path, "description": lead, "datePublished": when, "dateModified": asof,
              "isBasedOn": FDA, "license": "https://creativecommons.org/publicdomain/zero/1.0/", "about": {"@type": "Thing", "name": prod},
              "publisher": {"@type": "Organization", "name": SITE_NAME}}
        page(path, h1, lead[:300], body, upd, ld)
    # firm pages
    for key, ks in sorted(firms.items()):
        s = fslug[key]; path = f"/recalls/fda/firm/{s}/"
        name = recs[ks[0]]["f"] or "Unnamed firm"
        ks = sorted(ks, key=order, reverse=True)
        c1 = sum(1 for k in ks if recs[k].get("cl") == "Class I")
        og = sum(1 for k in ks if recs[k].get("st") == "Ongoing")
        h1 = f"{name}: FDA recalls ({n_(len(ks), 'recall')})"
        lead = (f"As of {asof} the FDA enforcement reports list {n_(len(ks), 'drug or food recall')} by {name} with a report date since {D['from']} "
                f"({c1} Class I, {og} ongoing); the latest was reported on {recs[ks[0]]['rd']}.")
        rows = [[f'<a href="/recalls/fda/{k.lower()}/">{e(k.upper())}</a>', recs[k]["rd"], recs[k]["t"], recs[k].get("cl", ""), recs[k].get("st", ""), short(recs[k]["pd"])] for k in ks[:MAXROWS]]
        body = (f"<h1>{e(h1)}</h1><p><b>{e(lead)}</b></p>" + table(["Recall", "Reported", "Type", "Class", "Status", "Product"], rows)
                + (f'<p class="meta">Showing the latest {MAXROWS} of {len(ks)}; all are in the <a href="/data/stats-fda-recalls.json">JSON</a>.</p>' if len(ks) > MAXROWS else "")
                + f'<p>Source: <a href="{FDA}">FDA Enforcement Report</a> via openFDA, fetched {e(asof)}. {e(NOTE)}</p><p><a href="/recalls/fda/">All FDA drug and food recalls</a> · {e(LIC)}</p>'
                + cite_box(f"“{e(name)} FDA recalls”, FDA enforcement reports via openFDA, compiled by Agent Web Census (agents.datacensus.org), {BASE_URL}{path}, data fetched {e(asof)}."))
        page(path, h1, lead[:300], body, upd, {"@context": "https://schema.org", "@type": "WebPage", "name": h1, "url": BASE_URL + path, "description": lead,
                                              "dateModified": asof, "isBasedOn": FDA, "license": "https://creativecommons.org/publicdomain/zero/1.0/"})
    # A-Z firm list pages
    fl = sorted(firms, key=lambda k: (recs[firms[k][0]]["f"].lower(), k))
    npg = (len(fl) + PER - 1) // PER
    for i in range(npg):
        chunk = fl[i * PER:(i + 1) * PER]
        path = f"/recalls/fda/firms/{i + 1}/"
        a, b = recs[firms[chunk[0]][0]]["f"], recs[firms[chunk[-1]][0]]["f"]
        h1 = f"FDA recalls by recalling firm, A–Z (page {i + 1} of {npg})"
        lead = f"Firms with an FDA drug or food recall reported since {D['from']}: {a} to {b} ({len(chunk)} firms on this page, {len(fl)} in total; data fetched {asof})."
        nav = " · ".join(f'<a href="/recalls/fda/firms/{j + 1}/">{j + 1}</a>' if j != i else f"<b>{j + 1}</b>" for j in range(npg))
        body = (f"<h1>{e(h1)}</h1><p><b>{e(lead)}</b></p><p>Pages: {nav}</p><ul>"
                + "".join(f'<li><a href="/recalls/fda/firm/{fslug[k]}/">{e(recs[firms[k][0]]["f"] or "Unnamed firm")}</a> <span class="meta">({len(firms[k])})</span></li>' for k in chunk)
                + f'</ul><p><a href="/recalls/fda/">All FDA drug and food recalls</a> · {e(LIC)}</p>')
        page(path, h1, lead[:300], body, upd, {"@context": "https://schema.org", "@type": "CollectionPage", "name": h1, "url": BASE_URL + path, "description": lead})
    # index
    cut = (dt.date.fromisoformat(asof) - dt.timedelta(days=30)).isoformat()
    def tab(R):
        rows = [[t] + [sum(1 for r in R if r["t"] == t and r.get("cl") == c) for c in CLS] + [sum(1 for r in R if r["t"] == t and r.get("st") == s) for s in STS] + [sum(1 for r in R if r["t"] == t)] for t in ("Drug", "Food")]
        rows.append(["Total"] + [sum(r[i] for r in rows) for i in range(1, 8)])
        return table(["Type"] + CLS + STS + ["Total"], rows, num_cols=range(1, 8))
    R24 = list(recs.values()); R30 = [r for r in R24 if r["rd"] >= cut]
    c1 = sum(1 for r in R30 if r.get("cl") == "Class I")
    lead = (f"As of {asof} the FDA enforcement reports list {len(R24):,} drug and food recalls reported since {D['from']}; {len(R30)} of them were reported in the last 30 days, {c1} of those Class I "
            f"(the most serious class). FDA data last updated {D['source_last_updated'] or asof}.")
    latest = sorted(recs, key=order, reverse=True)[:100]
    items = "".join(f'<li>{recs[k]["rd"]} <a href="/recalls/fda/{k.lower()}/">{e(short(recs[k]["pd"])[:45])}</a> <span class="meta">{e(recs[k]["t"][0])}, {e((recs[k].get("cl") or "?").replace("Class ", ""))}, {e((recs[k].get("st") or "?")[:4])}</span></li>' for k in latest)
    body = (f"<h1>FDA drug and food recalls (US), latest and by firm</h1><p><b>{e(lead)}</b></p>"
            + kpis([(len(R24), "Recalls, last 24 months"), (len(R30), "Reported in last 30 days"), (c1, "Class I, last 30 days"), (len(fl), "Recalling firms")])
            + "<h2>Last 30 days</h2>" + tab(R30) + "<h2>Last 24 months</h2>" + tab(R24)
            + "<h2>Latest 100 recalls</h2>" + f'<p class="meta">Date reported, product, then D(rug)/F(ood), class, status.</p><ul>{items}</ul>'
            + f'<h2>By recalling firm</h2><p><a href="/recalls/fda/firms/1/">Firms A–Z</a> ({len(fl)} firms, {npg} pages). Class I: reasonable probability of serious harm or death; Class II: temporary or reversible harm; Class III: unlikely to cause harm.</p>'
            + f'<p>Source: <a href="{FDA}">FDA Enforcement Report</a> via openFDA. {e(NOTE)} <a href="/data/stats-fda-recalls.json">JSON</a> · {e(LIC)} See also <a href="/recalls/vehicles/">US vehicle recalls</a>.</p>'
            + cite_box(f"FDA drug and food recalls, FDA enforcement reports via openFDA, compiled by Agent Web Census (agents.datacensus.org), {BASE_URL}/recalls/fda/, data fetched {e(asof)}."))
    page("/recalls/fda/", "FDA drug and food recalls: latest, by class and by firm", lead[:300], body, upd,
         {"@context": "https://schema.org", "@type": "CollectionPage", "name": "FDA drug and food recalls (US)", "url": BASE_URL + "/recalls/fda/", "description": lead, "isBasedOn": FDA,
          "license": "https://creativecommons.org/publicdomain/zero/1.0/"})
    return {"pages": len(recs) + len(firms) + npg + 1, "recalls": len(recs), "firms": len(firms)}
