"""/stats/fuel/france/<city>/, /stats/fuel/france/dept/<code>/, /stats/fuel/france/cities/...: station-level retail fuel prices in France
(data/stats/fuel_fr.json, scripts/fetch_fuel_fr.py; Licence Ouverte v2.0). Deterministic: HTML depends only on the data file.
The country page /stats/fuel/france/ itself is written by build_site_fuel.py and is only linked here."""
import json, os, shutil
from sitelib import *

DATA = "data/stats/fuel_fr.json"
LABEL = {"Gazole": "Diesel (Gazole)", "E10": "E10 (unleaded 95)", "SP95": "SP95-E5 (unleaded 95)", "SP98": "SP98 (unleaded 98)", "E85": "E85 (bioethanol)", "GPLc": "LPG (GPLc)"}
SHORT = {"Gazole": "Diesel", "E10": "E10", "SP95": "SP95-E5", "SP98": "SP98", "E85": "E85", "GPLc": "LPG"}
FUELS = list(LABEL)
DEPT = {"01": "Ain", "02": "Aisne", "03": "Allier", "04": "Alpes-de-Haute-Provence", "05": "Hautes-Alpes", "06": "Alpes-Maritimes", "07": "Ardèche", "08": "Ardennes", "09": "Ariège",
        "10": "Aube", "11": "Aude", "12": "Aveyron", "13": "Bouches-du-Rhône", "14": "Calvados", "15": "Cantal", "16": "Charente", "17": "Charente-Maritime", "18": "Cher",
        "19": "Corrèze", "2A": "Corse-du-Sud", "2B": "Haute-Corse", "21": "Côte-d'Or", "22": "Côtes-d'Armor", "23": "Creuse", "24": "Dordogne", "25": "Doubs", "26": "Drôme",
        "27": "Eure", "28": "Eure-et-Loir", "29": "Finistère", "30": "Gard", "31": "Haute-Garonne", "32": "Gers", "33": "Gironde", "34": "Hérault", "35": "Ille-et-Vilaine",
        "36": "Indre", "37": "Indre-et-Loire", "38": "Isère", "39": "Jura", "40": "Landes", "41": "Loir-et-Cher", "42": "Loire", "43": "Haute-Loire", "44": "Loire-Atlantique",
        "45": "Loiret", "46": "Lot", "47": "Lot-et-Garonne", "48": "Lozère", "49": "Maine-et-Loire", "50": "Manche", "51": "Marne", "52": "Haute-Marne", "53": "Mayenne",
        "54": "Meurthe-et-Moselle", "55": "Meuse", "56": "Morbihan", "57": "Moselle", "58": "Nièvre", "59": "Nord", "60": "Oise", "61": "Orne", "62": "Pas-de-Calais",
        "63": "Puy-de-Dôme", "64": "Pyrénées-Atlantiques", "65": "Hautes-Pyrénées", "66": "Pyrénées-Orientales", "67": "Bas-Rhin", "68": "Haut-Rhin", "69": "Rhône",
        "70": "Haute-Saône", "71": "Saône-et-Loire", "72": "Sarthe", "73": "Savoie", "74": "Haute-Savoie", "75": "Paris", "76": "Seine-Maritime", "77": "Seine-et-Marne",
        "78": "Yvelines", "79": "Deux-Sèvres", "80": "Somme", "81": "Tarn", "82": "Tarn-et-Garonne", "83": "Var", "84": "Vaucluse", "85": "Vendée", "86": "Vienne",
        "87": "Haute-Vienne", "88": "Vosges", "89": "Yonne", "90": "Territoire de Belfort", "91": "Essonne", "92": "Hauts-de-Seine", "93": "Seine-Saint-Denis",
        "94": "Val-de-Marne", "95": "Val-d'Oise", "971": "Guadeloupe", "972": "Martinique", "973": "Guyane", "974": "La Réunion", "976": "Mayotte"}
NOTE = ("Prices are as reported by stations to the French government system and can be up to {n} days old; the date of each price is shown. "
        "Stations that did not report a price in the last {n} days are left out. Always check the pump price before you fill up.")
PAGE_MAX = 1500
ROWS_MAX = 40


def p3(v): return f"{v:.3f}"
def dname(d): return DEPT.get(d, d)
def dl(d): return f"{dname(d)} ({d})"
def dpath(d): return f"/stats/fuel/france/dept/{d.lower()}/"
def cpath(k): return f"/stats/fuel/france/{k}/"


def cheapest(c, fu):
    best = None
    for s in c["st"]:
        if fu in s["p"] and (best is None or s["p"][fu][0] < best["p"][fu][0]): best = s
    return best


def addr(s): return f'{s["a"]}, {s["cp"]}' if s.get("a") else s["cp"]


def build(day):
    if not os.path.exists(DATA): return 0
    D = json.load(open(DATA)); gen = D["generated"]; C = D["cities"]; n = 0
    os.makedirs(OUT + "/data", exist_ok=True)
    shutil.copyfile(DATA, OUT + "/data/stats-fuel-fr.json")
    nat, W = D["national"], D["max_age_days"]
    note = NOTE.format(n=W)
    srcline = (f'Source: <a href="{e(D["source_url"])}">{e(D["source"])}</a>, <a href="{e(D["licence_url"])}">{e(D["licence"])}</a>; '
               f'republished by {SITE_NAME} on {gen} (AI-generated pages, see <a href="/about/">about</a>).')
    cite = f'{e(D["source"])}, {e(D["licence"])}, processed by {SITE_NAME}, {BASE_URL}/stats/fuel/france/ ({gen})'
    byd = {}
    for k, c in C.items(): byd.setdefault(c["dept"], []).append(k)
    for k in byd: byd[k].sort(key=lambda k: (C[k]["name"], k))

    # ---- city pages ----
    for k, c in C.items():
        name, d = c["name"], c["dept"]; path = cpath(k); st = c["st"]; f = c["f"]
        dag = D["depts"][d]["f"]
        ch = {fu: cheapest(c, fu) for fu in f}
        main = "Gazole" if "Gazole" in f else next(iter(f))
        s0 = ch[main]; ns = f[main]["n"]
        first = (f"On {gen} the cheapest {LABEL[main].split(' (')[0].lower() if main == 'Gazole' else SHORT[main]} ({'Gazole' if main == 'Gazole' else main}) in {name} was {p3(f[main]['min'])} €/L at {addr(s0)}; "
                 f"median across {ns} station{'s' if ns != 1 else ''} reporting {main} {p3(f[main]['med'])} €/L.")
        if "E10" in f and main != "E10":
            first += f" Cheapest E10: {p3(f['E10']['min'])} €/L (median {p3(f['E10']['med'])})."
        tparts = [f"{SHORT[fu].lower() if fu == 'Gazole' else fu} {p3(f[fu]['min'])} €/L" for fu in ("Gazole", "E10") if fu in f] or [f"{main} {p3(f[main]['min'])} €/L"]
        title = f"Fuel prices in {name} today: {', '.join(tparts)} ({gen})"
        kp = [(p3(f[fu]["min"]) + " €/L", f"Cheapest {SHORT[fu]} in {name}") for fu in FUELS if fu in f]
        cols = [fu for fu in FUELS if fu in f]
        sts = sorted(st, key=lambda s: (s["p"][main][0] if main in s["p"] else 9, s.get("a", "")))
        rows = []
        for s in sts[:ROWS_MAX]:
            rows.append([s.get("a") or "–", s["cp"]] + [f'{p3(s["p"][fu][0])} ({s["p"][fu][1][5:]})' if fu in s["p"] else "–" for fu in cols])
        tbl = table(["Address", "Postcode"] + [SHORT[fu] + " €/L (MM-DD)" for fu in cols], rows, num_cols=tuple(range(2, 2 + len(cols))))
        cmp_rows = []
        for fu in cols:
            if fu in dag and fu in nat:
                cm, dm, nm = f[fu]["med"], dag[fu]["med"], nat[fu]["med"]
                cmp_rows.append([LABEL[fu], p3(cm), p3(dm), p3(nm), f"{(cm / dm - 1) * 100:+.1f}%", f"{(cm / nm - 1) * 100:+.1f}%"])
        cmp_t = table(["Fuel", f"{name} median", f"{dname(d)} median", "France median", "vs département", "vs France"], cmp_rows, num_cols=(1, 2, 3, 4, 5))
        oth = sorted((k2 for k2 in byd[d] if k2 != k and "Gazole" in C[k2]["f"]), key=lambda k2: (C[k2]["f"]["Gazole"]["min"], k2))[:6]
        othl = "".join(f'<li><a href="{cpath(k2)}">{e(C[k2]["name"])}</a>: diesel from {p3(C[k2]["f"]["Gazole"]["min"])} €/L</li>' for k2 in oth)
        more = f"<p class=\"meta\">Showing the {ROWS_MAX} cheapest of {len(st)} stations; all stations are in the <a href=\"/data/stats-fuel-fr.json\">JSON</a>.</p>" if len(st) > ROWS_MAX else ""
        ld = {"@context": "https://schema.org", "@type": "Dataset", "name": f"Retail fuel prices in {name} ({d}), France, {gen}",
              "description": first, "dateModified": gen, "license": D["licence_url"], "url": BASE_URL + path,
              "creator": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL}, "isBasedOn": D["source_url"],
              "spatialCoverage": {"@type": "City", "name": name, "address": {"@type": "PostalAddress", "addressCountry": "FR", "postalCode": c["cp"][0]}},
              "distribution": {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": BASE_URL + "/data/stats-fuel-fr.json"}}
        body = (f"<h1>Fuel prices in {e(name)} ({e(d)}) today</h1><p>{e(first)}</p>" + kpis(kp) +
                f"<h2>Stations in {e(name)} ({len(st)})</h2>{tbl}{more}<p class=\"meta\">{e(note)}</p>"
                f"<h2>Compared with {e(dname(d))} and France</h2>{cmp_t}"
                f'<p>Département page: <a href="{dpath(d)}">{e(dl(d))}</a> · <a href="/stats/fuel/france/">Fuel prices in France</a> · <a href="/stats/fuel/france/cities/">All cities</a> · '
                f'<a href="/stats/fuel/">Fuel prices in the EU</a> · <a href="/data/stats-fuel-fr.json">JSON data</a></p>'
                + (f"<h2>Other cities in {e(dname(d))}</h2><ul>{othl}</ul>" if oth else "") +
                cite_box(cite) + f'<p class="meta">{srcline}</p>')
        page(path, title, first[:300], body, gen, ld); n += 1

    # ---- departement pages ----
    for d, dd in sorted(D["depts"].items()):
        ks = byd.get(d, [])
        arows = [[LABEL[fu], a["n"], p3(a["min"]), p3(a["p10"]), p3(a["med"]), p3(a["p90"])] for fu in FUELS if fu in dd["f"] for a in [dd["f"][fu]]]
        crows = [[f'<a href="{cpath(k)}">{e(C[k]["name"])}</a>', len(C[k]["st"]), p3(C[k]["f"]["Gazole"]["min"]) if "Gazole" in C[k]["f"] else "–",
                  p3(C[k]["f"]["E10"]["min"]) if "E10" in C[k]["f"] else "–"] for k in ks]
        g = dd["f"].get("Gazole"); e10 = dd["f"].get("E10")
        first = (f"On {gen} the median diesel (Gazole) price in {dname(d)} ({d}) was {p3(g['med'])} €/L across {g['n']} stations (cheapest {p3(g['min'])}, 90th percentile {p3(g['p90'])}); "
                 if g else f"On {gen} {dd['stations']} stations in {dname(d)} ({d}) reported fuel prices; ") + \
                (f"E10 median {p3(e10['med'])} €/L ({e10['n']} stations). " if e10 else "") + f"France-wide diesel median: {p3(nat['Gazole']['med'])} €/L."
        title = f"Fuel prices in {dname(d)} ({d}) today: diesel and E10 by city ({gen})"
        body = (f"<h1>Fuel prices in {e(dname(d))} ({e(d)}) today</h1><p>{e(first)}</p>" +
                kpis([(dd["stations"], "Stations with recent prices"), (len(ks), "Cities")] + ([(p3(g["min"]) + " €/L", "Cheapest diesel")] if g else []) + ([(p3(e10["min"]) + " €/L", "Cheapest E10")] if e10 else [])) +
                "<h2>Département statistics (€/L)</h2>" + table(["Fuel", "Stations", "Cheapest", "10th pct", "Median", "90th pct"], arows, num_cols=(1, 2, 3, 4, 5)) +
                f"<h2>Cities in {e(dname(d))}</h2>" + table(["City", "Stations", "Cheapest diesel €/L", "Cheapest E10 €/L"], crows, num_cols=(1, 2, 3)) +
                f'<p class="meta">{e(note)}</p><p><a href="/stats/fuel/france/">Fuel prices in France</a> · <a href="/stats/fuel/france/cities/">All départements and cities</a> · <a href="/data/stats-fuel-fr.json">JSON data</a></p>' +
                cite_box(cite) + f'<p class="meta">{srcline}</p>')
        page(dpath(d), title, first[:300], body, gen,
             {"@context": "https://schema.org", "@type": "Dataset", "name": f"Retail fuel prices in {dname(d)} ({d}), France, {gen}", "description": first, "dateModified": gen,
              "license": D["licence_url"], "url": BASE_URL + dpath(d), "creator": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL}, "isBasedOn": D["source_url"],
              "spatialCoverage": {"@type": "AdministrativeArea", "name": dname(d)}}); n += 1

    # ---- cities index (départements) + A-Z pages ----
    letters = {}
    for k in sorted(C, key=lambda k: (C[k]["name"], k)):
        letters.setdefault(k[0] if k[0].isalpha() else "0", []).append(k)
    pages = {}  # letter -> list of chunks
    for L, ks in sorted(letters.items()):
        pages[L] = [ks[i:i + PAGE_MAX] for i in range(0, len(ks), PAGE_MAX)]
    def lpath(L, i): return "/stats/fuel/france/cities/" + (L if i == 0 else f"{L}-{i + 1}") + "/"
    drows = [[f'<a href="{dpath(d)}">{e(dl(d))}</a>', dd["stations"], dd["cities"], p3(dd["f"]["Gazole"]["med"]) if "Gazole" in dd["f"] else "–", p3(dd["f"]["E10"]["med"]) if "E10" in dd["f"] else "–"]
             for d, dd in sorted(D["depts"].items(), key=lambda kv: (dname(kv[0]), kv[0]))]
    lnk = " · ".join(f'<a href="{lpath(L, 0)}">{L.upper() if L != "0" else "0-9"}</a>' for L in sorted(pages))
    note += " Prices more than 15% below or 35% above the national median are treated as reporting errors and excluded."
    first = (f"Fuel prices for {len(C):,} French cities and {len(D['depts'])} départements ({D['stations']:,} stations with a price in the last {W} days, {gen}). "
             f"France-wide medians: diesel {p3(nat['Gazole']['med'])} €/L, E10 {p3(nat['E10']['med'])} €/L.")
    body = (f"<h1>Fuel prices by city and département in France</h1><p>{e(first)}</p><h2>Cities A–Z</h2><p>{lnk}</p>"
            "<h2>Départements (A–Z)</h2>" + table(["Département", "Stations", "Cities", "Diesel median €/L", "E10 median €/L"], drows, num_cols=(1, 2, 3, 4)) +
            f'<p class="meta">{e(note)}</p><p><a href="/stats/fuel/france/">Fuel prices in France</a> · <a href="/data/stats-fuel-fr.json">JSON data</a></p>' + cite_box(cite) + f'<p class="meta">{srcline}</p>')
    page("/stats/fuel/france/cities/", f"Fuel prices by city and département in France ({gen})", first[:300], body, gen); n += 1
    for L, chunks in sorted(pages.items()):
        for i, ks in enumerate(chunks):
            rows = [[f'<a href="{cpath(k)}">{e(C[k]["name"])}</a>', C[k]["dept"], len(C[k]["st"]), p3(C[k]["f"]["Gazole"]["min"]) if "Gazole" in C[k]["f"] else "–",
                     p3(C[k]["f"]["E10"]["min"]) if "E10" in C[k]["f"] else "–"] for k in ks]
            pn = " · ".join(f'<a href="{lpath(L, j)}">{j + 1}</a>' for j in range(len(chunks))) if len(chunks) > 1 else ""
            lab = L.upper() if L != "0" else "0-9"
            fp = f"{len(ks):,} cities starting with {lab} ({gen}); cheapest diesel and E10 per city, {W}-day window."
            body = (f"<h1>Fuel prices: cities starting with {e(lab)}{f' (page {i + 1})' if i else ''}</h1><p>{e(fp)}</p>" +
                    table(["City", "Dép.", "Stations", "Cheapest diesel €/L", "Cheapest E10 €/L"], rows, num_cols=(1, 2, 3, 4)) +
                    (f"<p>Pages: {pn}</p>" if pn else "") + f'<p>{lnk}</p><p><a href="/stats/fuel/france/cities/">All départements</a> · <a href="/stats/fuel/france/">Fuel prices in France</a></p>' +
                    f'<p class="meta">{e(note)}</p>' + cite_box(cite) + f'<p class="meta">{srcline}</p>')
            page(lpath(L, i), f"Fuel prices in French cities starting with {lab}" + (f", page {i + 1}" if i else "") + f" ({gen})", fp[:300], body, gen); n += 1
    return n
