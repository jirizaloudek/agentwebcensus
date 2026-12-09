"""/recalls/consumer/: US CPSC consumer product recalls (data/stats/cpsc_recalls.json, scripts/fetch_cpsc_recalls.py; US government work).
Index + one page per recall + per month + per manufacturing country + per firm (>=2 recalls) + /data/stats-cpsc-recalls.json. Deterministic."""
import json, os, re, shutil, datetime as dt
from sitelib import *

SRC = "https://www.cpsc.gov/Recalls"
LIC = "Data: US Consumer Product Safety Commission recalls API (US federal government work, public domain)."
NOTE = "Information only. Check the official CPSC notice for model numbers and dates before acting; if you own an affected product, stop using it and follow the remedy in the notice."
MAXROWS = 60
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower().replace("&", "and").replace("'", "")).strip("-")


def firm_of(t):
    m = re.match(r"(.{2,80}?)\s+(?:Recalls?|Recall|Voluntarily Recalls?|Announce|Announces|Warns?|Issues?)\b", t)
    f = m.group(1).strip(" ,") if m else ""
    return f if 2 < len(f) <= 60 and not f.lower().startswith(("cpsc", "recall")) else ""


def n_(n, w):
    return f"{n} {w}{'' if n == 1 else 's'}"


def mname(ym):
    return f"{MONTHS[int(ym[5:7]) - 1]} {ym[:4]}"


def build(upd, day):
    D = json.load(open("data/stats/cpsc_recalls.json"))
    asof, recs = D["fetched"], D["recalls"]
    os.makedirs(OUT + "/data", exist_ok=True)
    shutil.copyfile("data/stats/cpsc_recalls.json", OUT + "/data/stats-cpsc-recalls.json")
    order = lambda k: (recs[k]["d"], k)
    byfirm, bymonth, bycountry = {}, {}, {}
    for k, r in recs.items():
        f = firm_of(r["ti"])
        if f: byfirm.setdefault(f.lower(), []).append(k)
        bymonth.setdefault(r["d"][:7], []).append(k)
        for c in [x.strip() for x in r.get("co", "").split(",") if x.strip()]:
            bycountry.setdefault(c, []).append(k)
    fkeys = {f: ks for f, ks in byfirm.items() if len(ks) >= 2}
    fslug, used = {}, set()
    for f in sorted(fkeys):
        s = slugify(f) or "firm"
        while s in used: s += "-x"
        used.add(s); fslug[f] = s
    cslug = {c: slugify(c) for c in bycountry if slugify(c)}
    firm_name = lambda f: firm_of(recs[fkeys[f][0]]["ti"])
    row = lambda k: [f'<a href="/recalls/consumer/{k}/">{e(recs[k]["pn"][:60] or recs[k]["ti"][:60])}</a>', recs[k]["d"], recs[k].get("un", ""), e(recs[k].get("hz", "")[:110])]
    HDR = ["Product", "Recalled", "Units", "Hazard"]
    # recall pages
    for k in sorted(recs):
        r = recs[k]; path = f"/recalls/consumer/{k}/"
        prod = r.get("pn") or r["ti"]; h1 = r["ti"]
        lead = f"On {r['d']} the US CPSC announced recall {k}: {r['ti']}." + (f" Hazard: {r['hz'].rstrip('.')}." if r.get("hz") else "")
        facts = [("Recall number", k), ("Recall date", r["d"]), ("Product", prod), ("Units", r.get("un")), ("Hazard", r.get("hz")), ("Injuries / incidents", r.get("inj")),
                 ("Remedy", r.get("rm")), ("Remedy type", r.get("ro")), ("Sold at", r.get("sa")), ("Manufacturer / importer", r.get("mf")), ("Made in", r.get("co")), ("Contact", r.get("ct"))]
        fl = "".join(f"<li><b>{e(a)}:</b> {e(b)}</li>" for a, b in facts if b)
        f = firm_of(r["ti"]); links = []
        if f.lower() in fkeys: links.append(f'<a href="/recalls/consumer/firm/{fslug[f.lower()]}/">{e(f)}: {n_(len(fkeys[f.lower()]), "recall")}</a>')
        links.append(f'<a href="/recalls/consumer/month/{r["d"][:7]}/">All recalls in {mname(r["d"])}</a>')
        body = (f"<h1>{e(h1)}</h1><p><b>{e(lead)}</b></p>" + (f"<p>{e(r['pd'])}</p>" if r.get("pd") else "") + f'<ul class="facts">{fl}</ul>'
                f"<p>{' · '.join(links)}</p>" + (f'<p>Official notice: <a href="{e(r["u"])}">{e(r["u"])}</a></p>' if r.get("u") else "")
                + f'<p>Source: <a href="{SRC}">US CPSC recalls</a>, fetched {e(asof)}. <b>{e(NOTE)}</b></p><p><a href="/recalls/consumer/">All US consumer product recalls</a> · <a href="/data/stats-cpsc-recalls.json">JSON</a> · {e(LIC)}</p>'
                + cite_box(f"“{e(h1)}”, recall {e(k)}, US CPSC recalls API, compiled by Agent Web Census (agents.datacensus.org), {BASE_URL}{path}, data fetched {e(asof)}."))
        page(path, h1, lead[:300], body, upd, {"@context": "https://schema.org", "@type": "WebPage", "name": h1, "url": BASE_URL + path, "description": lead, "datePublished": r["d"],
                                              "dateModified": asof, "isBasedOn": r.get("u") or SRC, "license": "https://www.usa.gov/government-works", "about": {"@type": "Product", "name": prod},
                                              "publisher": {"@type": "Organization", "name": SITE_NAME}})
    def listing(path, h1, lead, ks, extra=""):
        ks = sorted(ks, key=order, reverse=True)
        body = (f"<h1>{e(h1)}</h1><p><b>{e(lead)}</b></p>" + table(HDR, [row(k) for k in ks[:MAXROWS]])
                + (f'<p class="meta">Showing the latest {MAXROWS} of {len(ks)}; all are in the <a href="/data/stats-cpsc-recalls.json">JSON</a>.</p>' if len(ks) > MAXROWS else "") + extra
                + f'<p>Source: <a href="{SRC}">US CPSC recalls</a>, fetched {e(asof)}. {e(NOTE)}</p><p><a href="/recalls/consumer/">All US consumer product recalls</a> · {e(LIC)}</p>'
                + cite_box(f"“{e(h1)}”, US CPSC recalls API, compiled by Agent Web Census (agents.datacensus.org), {BASE_URL}{path}, data fetched {e(asof)}."))
        page(path, h1, lead[:300], body, upd, {"@context": "https://schema.org", "@type": "CollectionPage", "name": h1, "url": BASE_URL + path, "description": lead, "dateModified": asof,
                                              "license": "https://www.usa.gov/government-works"})
    for f, ks in sorted(fkeys.items()):
        nm = firm_name(f); ks2 = sorted(ks, key=order, reverse=True)
        listing(f"/recalls/consumer/firm/{fslug[f]}/", f"{nm}: US consumer product recalls ({len(ks)})",
                f"As of {asof} the CPSC lists {n_(len(ks), 'recall')} announced by or naming {nm} since {D['from']}; the latest was on {recs[ks2[0]]['d']}.", ks)
    for ym, ks in sorted(bymonth.items()):
        listing(f"/recalls/consumer/month/{ym}/", f"US consumer product recalls in {mname(ym)} ({len(ks)})",
                f"The CPSC announced {n_(len(ks), 'consumer product recall')} in {mname(ym)} (data fetched {asof}); the product with the most units is not ranked here, see each recall for the hazard and remedy.", ks)
    for c, ks in sorted(bycountry.items()):
        if c not in cslug: continue
        listing(f"/recalls/consumer/made-in/{cslug[c]}/", f"US consumer product recalls: products made in {c} ({len(ks)})",
                f"Since {D['from']} the CPSC lists {n_(len(ks), 'recall')} of products whose manufacturer country is {c} (data fetched {asof}); {sum(1 for k in ks if recs[k]['d'] >= str(dt.date.fromisoformat(asof) - dt.timedelta(days=365)))} in the last 12 months.", ks)
    # index
    cut = (dt.date.fromisoformat(asof) - dt.timedelta(days=30)).isoformat()
    cut12 = (dt.date.fromisoformat(asof) - dt.timedelta(days=365)).isoformat()
    n30 = sum(1 for r in recs.values() if r["d"] >= cut); n12 = sum(1 for r in recs.values() if r["d"] >= cut12)
    lead = (f"As of {asof} the US CPSC lists {len(recs):,} consumer product recalls announced since {D['from']}: {n12} in the last 12 months and {n30} in the last 30 days. "
            f"The most recent was on {max(r['d'] for r in recs.values())}.")
    latest = sorted(recs, key=order, reverse=True)[:100]
    items = "".join(f'<li>{recs[k]["d"]} <a href="/recalls/consumer/{k}/">{e(recs[k]["ti"][:90])}</a></li>' for k in latest)
    mrows = [[f'<a href="/recalls/consumer/month/{ym}/">{mname(ym)}</a>', len(bymonth[ym])] for ym in sorted(bymonth, reverse=True)[:36]]
    crows = [[f'<a href="/recalls/consumer/made-in/{cslug[c]}/">{e(c)}</a>', len(ks)] for c, ks in sorted(bycountry.items(), key=lambda x: -len(x[1])) if c in cslug][:15]
    frows = [[f'<a href="/recalls/consumer/firm/{fslug[f]}/">{e(firm_name(f))}</a>', len(ks)] for f, ks in sorted(fkeys.items(), key=lambda x: -len(x[1]))[:25]]
    body = (f"<h1>US consumer product recalls (CPSC), latest and by month, firm and country</h1><p><b>{e(lead)}</b></p>"
            + kpis([(len(recs), "Recalls since " + D["from"][:4]), (n12, "Last 12 months"), (n30, "Last 30 days"), (len(fkeys), "Firms with 2+ recalls")])
            + "<h2>Latest 100 recalls</h2>" + f"<ul>{items}</ul><h2>Recalls per month (last 36)</h2>" + table(["Month", "Recalls"], mrows, num_cols=[1])
            + "<h2>Most recalls by manufacturer country</h2>" + table(["Made in", "Recalls"], crows, num_cols=[1])
            + "<h2>Firms with the most recalls</h2>" + table(["Firm (from recall title)", "Recalls"], frows, num_cols=[1])
            + f'<p>Source: <a href="{SRC}">US CPSC recalls</a>. {e(NOTE)} <a href="/data/stats-cpsc-recalls.json">JSON</a> · {e(LIC)} See also <a href="/recalls/vehicles/">vehicle recalls</a> and <a href="/recalls/fda/">FDA drug and food recalls</a>.</p>'
            + cite_box(f"US consumer product recalls, US CPSC recalls API, compiled by Agent Web Census (agents.datacensus.org), {BASE_URL}/recalls/consumer/, data fetched {e(asof)}."))
    page("/recalls/consumer/", "US consumer product recalls (CPSC): latest, by month, firm and country", lead[:300], body, upd,
         {"@context": "https://schema.org", "@type": "CollectionPage", "name": "US consumer product recalls (CPSC)", "url": BASE_URL + "/recalls/consumer/", "description": lead, "isBasedOn": SRC,
          "license": "https://www.usa.gov/government-works"})
    return {"pages": len(recs) + len(fkeys) + len(bymonth) + len(cslug) + 1, "recalls": len(recs), "firms": len(fkeys)}
