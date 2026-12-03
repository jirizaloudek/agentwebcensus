"""/stats/drug-shortages/: "Is <drug> in shortage?" pages from the FDA Drug Shortage Database (openFDA, CC0; data/stats/drug_shortages.json,
scripts/fetch_drug_shortages.py). Index + one page per generic drug + /data/stats-drug-shortages.json. Deterministic: no build timestamps in HTML."""
import json, os, shutil
from sitelib import *

FDA = "https://dps.fda.gov/drugshortages"
LIC = "Data: US Food and Drug Administration, Drug Shortage Database via openFDA (CC0 1.0 public domain dedication, open.fda.gov/license)."
MED = "Information only, not medical advice. Ask a pharmacist or prescriber before changing any medicine; do not stop taking a prescribed drug because of this page."
MAXROWS = 60


def n_(n, w):
    return f"{n} {w}{'' if n == 1 else 's'}"


def lead_for(D, asof):
    P = D["presentations"]; N = len(P); name = D["name"]
    cur = sum(1 for p in P if p["status"] == "Current")
    tbd = sum(1 for p in P if p["status"] == "To Be Discontinued")
    lu = D["latest_update"] or "unknown"
    if D["status"] == "Current":
        return (f"Yes — as of {asof} the FDA drug shortage database lists {name} as a current shortage ({cur} of {n_(N, 'presentation')} affected; latest FDA update {lu}).")
    if D["status"] == "To Be Discontinued":
        return (f"Not as a current shortage — as of {asof} the FDA drug shortage database lists {name} as to be discontinued for {tbd} of {n_(N, 'presentation')} "
                f"(a discontinuation notice, not an active shortage; latest FDA update {lu}).")
    return f"No — as of {asof} the FDA drug shortage database lists the shortage of {name} as resolved ({n_(N, 'presentation')}; latest FDA update {lu})."


def build(upd, day):
    D = json.load(open("data/stats/drug_shortages.json"))
    drugs = D["drugs"]; asof = D["fetched"]
    os.makedirs(OUT + "/data", exist_ok=True)
    shutil.copyfile("data/stats/drug_shortages.json", OUT + "/data/stats-drug-shortages.json")
    # compact file for the MCP worker (10 ms CPU budget): one row per drug
    lite = {"fetched": D["fetched"], "source_last_updated": D.get("source_last_updated"), "drugs": [
        [s, d["name"], d["status"], d.get("latest_update"), sum(1 for p in d["presentations"] if p["status"] == "Current"), len(d["presentations"]),
         next((p["reason"] for p in d["presentations"] if p.get("reason")), "")[:120], (d.get("categories") or [""])[0]] for s, d in sorted(D["drugs"].items())]}
    json.dump(lite, open(OUT + "/data/stats-drug-shortages-lite.json", "w"), separators=(",", ":"))
    cnt = {"Current": 0, "To Be Discontinued": 0, "Resolved": 0}
    for s, d in drugs.items(): cnt[d["status"]] += 1
    for s, d in sorted(drugs.items()):
        name = d["name"]; P = d["presentations"]; path = f"/stats/drug-shortages/{s}/"
        cur = sum(1 for p in P if p["status"] == "Current")
        unav = sum(1 for p in P if p["status"] == "Current" and p["availability"] in ("Unavailable", "Unvailable"))
        lead = lead_for(d, asof)
        h1 = f"Is {name} in shortage? (US FDA status)"
        reasons = {}
        for p in P:
            if p["reason"] and p["status"] != "Resolved": reasons.setdefault(p["reason"], 0); reasons[p["reason"]] += 1
        notes = {}
        for p in P:
            if p.get("related_info") and p["status"] != "Resolved": notes.setdefault(p["related_info"], 0); notes[p["related_info"]] += 1
        rows = [[p["presentation"][:140], p["company"], p["status"], p["availability"] or "–", p["update_date"] or "–"] for p in P[:MAXROWS]]
        body = (f"<h1>{e(h1)}</h1><p><b>{e(lead)}</b></p>"
                + kpis([(d["status"], "Overall FDA status"), (cur, "Presentations in current shortage"), (len(P), "Presentations listed"), (d["latest_update"] or "–", "Latest FDA update")])
                + (f"<p>{unav} of the {cur} current-shortage presentations are listed by the FDA as unavailable.</p>" if cur else "")
                + (f'<p class="meta">Therapeutic category: {e("; ".join(d["categories"]))}</p>' if d["categories"] else "")
                + "<h2>Presentations</h2>" + table(["Presentation", "Company", "Status", "Availability", "FDA update"], rows)
                + (f"<p class=\"meta\">Showing {MAXROWS} of {len(P)} presentations; all are in the <a href=\"/data/stats-drug-shortages.json\">JSON</a>.</p>" if len(P) > MAXROWS else ""))
        if reasons:
            body += "<h2>Reason given by the FDA</h2><ul>" + "".join(f"<li>FDA text: “{e(r)}” ({n_(c, 'presentation')})</li>" for r, c in sorted(reasons.items(), key=lambda kv: -kv[1])[:6]) + "</ul>"
        if notes:
            body += "<h2>Notes from the FDA listing</h2><ul>" + "".join(f"<li>FDA text: “{e(r[:300])}” ({n_(c, 'presentation')})</li>" for r, c in sorted(notes.items(), key=lambda kv: -kv[1])[:6]) + "</ul>"
        body += (f'<p>Source: <a href="{FDA}">FDA Drug Shortages database</a> (also see <a href="https://www.ashp.org/drug-shortages/current-shortages">ASHP</a>, which tracks shortages independently and may differ). '
                 f'FDA records are fetched via openFDA; status and wording above are the FDA’s. Data fetched {e(asof)}.</p>'
                 f'<p><b>{e(MED)}</b></p><p><a href="/stats/drug-shortages/">All US drug shortages</a> · <a href="/data/stats-drug-shortages.json">JSON</a> · {e(LIC)}</p>'
                 + cite_box(f"“{e(name)} shortage status”, FDA Drug Shortage Database via openFDA, compiled by Agent Web Census (agents.datacensus.org), {BASE_URL}{path}, data fetched {e(asof)}."))
        ld = {"@context": "https://schema.org", "@type": "WebPage", "name": h1, "url": BASE_URL + path, "description": lead,
              "dateModified": d["latest_update"] or asof, "isBasedOn": FDA, "license": "https://creativecommons.org/publicdomain/zero/1.0/",
              "about": {"@type": "Drug", "name": name}}
        page(path, h1, lead[:300], body, upd, ld)
    # index
    cur_l = sorted((d["name"], s, d) for s, d in drugs.items() if d["status"] == "Current")
    tot_p = sum(len(d["presentations"]) for d in drugs.values())
    lead = (f"As of {asof} the FDA drug shortage database lists {cnt['Current']} drugs in current shortage, {cnt['To Be Discontinued']} drugs with only discontinuation notices (drugs that are also in current shortage are counted as current) and "
            f"{cnt['Resolved']} resolved shortages ({tot_p:,} presentations in total; FDA data last updated {D['source_last_updated'] or asof}).")
    li = lambda s, d, extra="": f'<li><a href="/stats/drug-shortages/{s}/">{e(d["name"])}</a>{extra}</li>'
    body = (f"<h1>US drug shortages today (FDA database)</h1><p><b>{e(lead)}</b></p>"
            + kpis([(cnt["Current"], "Drugs in current shortage"), (cnt["To Be Discontinued"], "Only discontinuation notices"), (cnt["Resolved"], "Resolved"), (tot_p, "Presentations listed")])
            + "<h2>Current shortages</h2><ul>" + "".join(li(s, d, f' <span class="meta">({sum(1 for p in d["presentations"] if p["status"] == "Current")} of {len(d["presentations"])} presentations, FDA update {e(d["latest_update"])})</span>') for _, s, d in cur_l) + "</ul>"
            + "<h2>All drugs A–Z</h2><ul>" + "".join(li(s, d, f' <span class="meta">({e(d["status"])})</span>') for s, d in sorted(drugs.items(), key=lambda kv: kv[1]["name"].lower())) + "</ul>"
            + f'<p>Source: <a href="{FDA}">FDA Drug Shortages</a> via openFDA. {e(MED)} <a href="/data/stats-drug-shortages.json">JSON</a> · {e(LIC)}</p>'
            + cite_box(f"US drug shortages, FDA Drug Shortage Database via openFDA, compiled by Agent Web Census (agents.datacensus.org), {BASE_URL}/stats/drug-shortages/, data fetched {e(asof)}."))
    page("/stats/drug-shortages/", "US drug shortages today: FDA database, one page per drug", lead[:300], body, upd,
         {"@context": "https://schema.org", "@type": "WebPage", "name": "US drug shortages today (FDA database)", "url": BASE_URL + "/stats/drug-shortages/", "description": lead, "isBasedOn": FDA})
    return {"pages": len(drugs) + 1, "drugs": len(drugs), **{k: v for k, v in cnt.items()}}
