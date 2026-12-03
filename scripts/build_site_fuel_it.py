"""/stats/fuel/italy/<comune>-<pr>/, /stats/fuel/italy/province/<pr>/, /stats/fuel/italy/cities/...: station-level retail fuel prices in Italy
(data/stats/fuel_it.json, scripts/fetch_fuel_it.py; IODL 2.0). Deterministic: HTML depends only on the data file.
KPIs use self-service prices. The country page /stats/fuel/italy/ itself is written by build_site_fuel.py and is only linked here."""
import json, os, shutil
from sitelib import *

DATA = "data/stats/fuel_it.json"
LABEL = {"Benzina": "Petrol (Benzina)", "Gasolio": "Diesel (Gasolio)", "GPL": "LPG (GPL)", "Metano": "CNG (Metano, €/kg)"}
SHORT = {"Benzina": "Petrol", "Gasolio": "Diesel", "GPL": "LPG", "Metano": "CNG"}
FUELS = list(LABEL)
PROV = {"AG": "Agrigento", "AL": "Alessandria", "AN": "Ancona", "AO": "Aosta", "AP": "Ascoli Piceno", "AQ": "L'Aquila", "AR": "Arezzo", "AT": "Asti", "AV": "Avellino", "BA": "Bari",
        "BG": "Bergamo", "BI": "Biella", "BL": "Belluno", "BN": "Benevento", "BO": "Bologna", "BR": "Brindisi", "BS": "Brescia", "BT": "Barletta-Andria-Trani", "BZ": "Bolzano",
        "CA": "Cagliari", "CB": "Campobasso", "CE": "Caserta", "CH": "Chieti", "CL": "Caltanissetta", "CN": "Cuneo", "CO": "Como", "CR": "Cremona", "CS": "Cosenza", "CT": "Catania",
        "CZ": "Catanzaro", "EN": "Enna", "FC": "Forlì-Cesena", "FE": "Ferrara", "FG": "Foggia", "FI": "Firenze", "FM": "Fermo", "FR": "Frosinone", "GE": "Genova", "GO": "Gorizia",
        "GR": "Grosseto", "IM": "Imperia", "IS": "Isernia", "KR": "Crotone", "LC": "Lecco", "LE": "Lecce", "LI": "Livorno", "LO": "Lodi", "LT": "Latina", "LU": "Lucca",
        "MB": "Monza e Brianza", "MC": "Macerata", "ME": "Messina", "MI": "Milano", "MN": "Mantova", "MO": "Modena", "MS": "Massa-Carrara", "MT": "Matera", "NA": "Napoli",
        "NO": "Novara", "NU": "Nuoro", "OR": "Oristano", "PA": "Palermo", "PC": "Piacenza", "PD": "Padova", "PE": "Pescara", "PG": "Perugia", "PI": "Pisa", "PN": "Pordenone",
        "PO": "Prato", "PR": "Parma", "PT": "Pistoia", "PU": "Pesaro e Urbino", "PV": "Pavia", "PZ": "Potenza", "RA": "Ravenna", "RC": "Reggio Calabria", "RE": "Reggio Emilia",
        "RG": "Ragusa", "RI": "Rieti", "RM": "Roma", "RN": "Rimini", "RO": "Rovigo", "SA": "Salerno", "SI": "Siena", "SO": "Sondrio", "SP": "La Spezia", "SR": "Siracusa",
        "SS": "Sassari", "SU": "Sud Sardegna", "SV": "Savona", "TA": "Taranto", "TE": "Teramo", "TN": "Trento", "TO": "Torino", "TP": "Trapani", "TR": "Terni", "TS": "Trieste",
        "TV": "Treviso", "UD": "Udine", "VA": "Varese", "VB": "Verbano-Cusio-Ossola", "VC": "Vercelli", "VE": "Venezia", "VI": "Vicenza", "VR": "Verona", "VT": "Viterbo", "VV": "Vibo Valentia"}
NOTE = ("Prices are as communicated by station operators to the Italian ministry (MIMIT) and can be up to {n} days old; the date of each price is shown. "
        "Petrol and diesel figures are self-service (\"self\") prices; the full-service (\"servito\") price is shown separately when it differs. "
        "LPG and CNG have no self/served split (CNG is priced per kg). Premium and other fuel variants are not included. "
        "Stations without a price in the last {n} days are left out. Always check the pump price before you fill up.")
PAGE_MAX = 1500
ROWS_MAX = 40
PRE = "/stats/fuel/italy/"


def p3(v): return f"{v:.3f}"
def pname(d): return PROV.get(d, d)
def pl(d): return f"{pname(d)} ({d})"
def ppath(d): return f"{PRE}province/{d.lower()}/"
def cpath(k): return f"{PRE}{k}/"


def cheapest(c, fu):
    best = None
    for s in c["st"]:
        if fu in s["p"] and (best is None or s["p"][fu][0] < best["p"][fu][0]): best = s
    return best


def addr(s): return s.get("a") or "address n/a"


def cell(s, fu):
    if fu not in s["p"]: return "–"
    out = f'{p3(s["p"][fu][0])} ({s["p"][fu][1][5:]})'
    if fu in s.get("s", {}): out += f' · served {p3(s["s"][fu][0])}'
    return out


def build(day):
    if not os.path.exists(DATA): return 0
    D = json.load(open(DATA)); gen = D["generated"]; C = D["cities"]; n = 0
    os.makedirs(OUT + "/data", exist_ok=True)
    shutil.copyfile(DATA, OUT + "/data/stats-fuel-it.json")
    nat, W = D["national"], D["max_age_days"]
    note = NOTE.format(n=W)
    srcline = (f'Source: <a href="{e(D["source_url"])}">{e(D["source"])}</a>, <a href="{e(D["licence_url"])}">{e(D["licence"])}</a>; '
               f'republished by {SITE_NAME} on {gen} (AI-generated pages, see <a href="/about/">about</a>).')
    cite = f'{e(D["source"])}, {e(D["licence"])}, processed by {SITE_NAME}, {BASE_URL}{PRE} ({gen})'
    byd = {}
    for k, c in C.items(): byd.setdefault(c["prov"], []).append(k)
    for k in byd: byd[k].sort(key=lambda k: (C[k]["name"], k))
    JSONL = '<a href="/data/stats-fuel-it.json">JSON data</a>'

    # ---- comune pages ----
    for k, c in C.items():
        name, d = c["name"], c["prov"]; path = cpath(k); st = c["st"]; f = c["f"]
        dag = D["provs"][d]["f"]
        ch = {fu: cheapest(c, fu) for fu in f}
        main = "Gasolio" if "Gasolio" in f else next(iter(f))
        s0 = ch[main]; ns = f[main]["n"]
        first = (f"On {gen} the cheapest self-service {SHORT[main].lower()} ({main}) in {name} ({d}) was {p3(f[main]['min'])} €/L at {addr(s0)}; "
                 f"median across {ns} station{'s' if ns != 1 else ''} {p3(f[main]['med'])} €/L.")
        if "Benzina" in f and main != "Benzina":
            first += f" Cheapest self-service petrol (Benzina): {p3(f['Benzina']['min'])} €/L (median {p3(f['Benzina']['med'])})."
        tparts = [f"{SHORT[fu].lower()} {p3(f[fu]['min'])} €/L" for fu in ("Gasolio", "Benzina") if fu in f] or [f"{main} {p3(f[main]['min'])} €/L"]
        title = f"Fuel prices in {name} ({d}) today: {', '.join(tparts)} ({gen})"
        kp = [(p3(f[fu]["min"]) + (" €/kg" if fu == "Metano" else " €/L"), f"Cheapest {SHORT[fu]} in {name}") for fu in FUELS if fu in f]
        cols = [fu for fu in FUELS if fu in f]
        sts = sorted(st, key=lambda s: (s["p"][main][0] if main in s["p"] else 9, s.get("a", "")))
        rows = []
        for s in sts[:ROWS_MAX]:
            rows.append([e(s.get("b") or "–"), e(s.get("a") or "–")] + [cell(s, fu) for fu in cols])
        tbl = table(["Brand", "Address"] + [SHORT[fu] + (" €/kg" if fu == "Metano" else " €/L") + " (MM-DD)" for fu in cols], rows, num_cols=tuple(range(2, 2 + len(cols))))
        cmp_rows = []
        for fu in cols:
            if fu in dag and fu in nat:
                cm, dm, nm = f[fu]["med"], dag[fu]["med"], nat[fu]["med"]
                cmp_rows.append([LABEL[fu], p3(cm), p3(dm), p3(nm), f"{(cm / dm - 1) * 100:+.1f}%", f"{(cm / nm - 1) * 100:+.1f}%"])
        cmp_t = table(["Fuel", f"{name} median", f"{pname(d)} median", "Italy median", "vs province", "vs Italy"], cmp_rows, num_cols=(1, 2, 3, 4, 5))
        oth = sorted((k2 for k2 in byd[d] if k2 != k and "Gasolio" in C[k2]["f"]), key=lambda k2: (C[k2]["f"]["Gasolio"]["min"], k2))[:6]
        othl = "".join(f'<li><a href="{cpath(k2)}">{e(C[k2]["name"])}</a>: diesel from {p3(C[k2]["f"]["Gasolio"]["min"])} €/L</li>' for k2 in oth)
        more = f"<p class=\"meta\">Showing the {ROWS_MAX} cheapest of {len(st)} stations; all stations are in the <a href=\"/data/stats-fuel-it.json\">JSON</a>.</p>" if len(st) > ROWS_MAX else ""
        ld = {"@context": "https://schema.org", "@type": "Dataset", "name": f"Retail fuel prices in {name} ({d}), Italy, {gen}",
              "description": first, "dateModified": gen, "license": D["licence_url"], "url": BASE_URL + path,
              "creator": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL}, "isBasedOn": D["source_url"],
              "spatialCoverage": {"@type": "City", "name": name, "address": {"@type": "PostalAddress", "addressCountry": "IT", "addressRegion": d}},
              "distribution": {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": BASE_URL + "/data/stats-fuel-it.json"}}
        body = (f"<h1>Fuel prices in {e(name)} ({e(d)}) today</h1><p>{e(first)}</p>" + kpis(kp) +
                f"<h2>Stations in {e(name)} ({len(st)})</h2>{tbl}{more}<p class=\"meta\">{e(note)}</p>"
                f"<h2>Compared with {e(pname(d))} and Italy</h2>{cmp_t}"
                f'<p>Province page: <a href="{ppath(d)}">{e(pl(d))}</a> · <a href="{PRE}">Fuel prices in Italy</a> · <a href="{PRE}cities/">All comuni</a> · '
                f'<a href="/stats/fuel/">Fuel prices in the EU</a> · {JSONL}</p>'
                + (f"<h2>Other comuni in {e(pname(d))}</h2><ul>{othl}</ul>" if oth else "") +
                cite_box(cite) + f'<p class="meta">{srcline}</p>')
        page(path, title, first[:300], body, gen, ld); n += 1

    # ---- province pages ----
    for d, dd in sorted(D["provs"].items()):
        ks = byd.get(d, [])
        arows = [[LABEL[fu], a["n"], p3(a["min"]), p3(a["p10"]), p3(a["med"]), p3(a["p90"])] for fu in FUELS if fu in dd["f"] for a in [dd["f"][fu]]]
        crows = [[f'<a href="{cpath(k)}">{e(C[k]["name"])}</a>', len(C[k]["st"]), p3(C[k]["f"]["Gasolio"]["min"]) if "Gasolio" in C[k]["f"] else "–",
                  p3(C[k]["f"]["Benzina"]["min"]) if "Benzina" in C[k]["f"] else "–"] for k in ks]
        g = dd["f"].get("Gasolio"); b = dd["f"].get("Benzina")
        first = (f"On {gen} the median self-service diesel (Gasolio) price in the province of {pname(d)} ({d}) was {p3(g['med'])} €/L across {g['n']} stations (cheapest {p3(g['min'])}, 90th percentile {p3(g['p90'])}); "
                 if g else f"On {gen} {dd['stations']} stations in the province of {pname(d)} ({d}) reported fuel prices; ") + \
                (f"petrol (Benzina) median {p3(b['med'])} €/L ({b['n']} stations). " if b else "") + f"Italy-wide diesel median: {p3(nat['Gasolio']['med'])} €/L."
        title = f"Fuel prices in {pname(d)} ({d}) today: diesel and petrol by comune ({gen})"
        body = (f"<h1>Fuel prices in {e(pname(d))} ({e(d)}) today</h1><p>{e(first)}</p>" +
                kpis([(dd["stations"], "Stations with recent prices"), (len(ks), "Comuni")] + ([(p3(g["min"]) + " €/L", "Cheapest diesel")] if g else []) + ([(p3(b["min"]) + " €/L", "Cheapest petrol")] if b else [])) +
                "<h2>Province statistics (€/L; CNG €/kg)</h2>" + table(["Fuel", "Stations", "Cheapest", "10th pct", "Median", "90th pct"], arows, num_cols=(1, 2, 3, 4, 5)) +
                f"<h2>Comuni in {e(pname(d))}</h2>" + table(["Comune", "Stations", "Cheapest diesel €/L", "Cheapest petrol €/L"], crows, num_cols=(1, 2, 3)) +
                f'<p class="meta">{e(note)}</p><p><a href="{PRE}">Fuel prices in Italy</a> · <a href="{PRE}cities/">All provinces and comuni</a> · {JSONL}</p>' +
                cite_box(cite) + f'<p class="meta">{srcline}</p>')
        page(ppath(d), title, first[:300], body, gen,
             {"@context": "https://schema.org", "@type": "Dataset", "name": f"Retail fuel prices in {pname(d)} ({d}), Italy, {gen}", "description": first, "dateModified": gen,
              "license": D["licence_url"], "url": BASE_URL + ppath(d), "creator": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL}, "isBasedOn": D["source_url"],
              "spatialCoverage": {"@type": "AdministrativeArea", "name": pname(d)}}); n += 1

    # ---- cities index (provinces) + A-Z pages ----
    letters = {}
    for k in sorted(C, key=lambda k: (C[k]["name"], k)):
        letters.setdefault(k[0] if k[0].isalpha() else "0", []).append(k)
    pages = {}
    for L, ks in sorted(letters.items()):
        pages[L] = [ks[i:i + PAGE_MAX] for i in range(0, len(ks), PAGE_MAX)]
    def lpath(L, i): return PRE + "cities/" + (L if i == 0 else f"{L}-{i + 1}") + "/"
    drows = [[f'<a href="{ppath(d)}">{e(pl(d))}</a>', dd["stations"], dd["cities"], p3(dd["f"]["Gasolio"]["med"]) if "Gasolio" in dd["f"] else "–", p3(dd["f"]["Benzina"]["med"]) if "Benzina" in dd["f"] else "–"]
             for d, dd in sorted(D["provs"].items(), key=lambda kv: (pname(kv[0]), kv[0]))]
    lnk = " · ".join(f'<a href="{lpath(L, 0)}">{L.upper() if L != "0" else "0-9"}</a>' for L in sorted(pages))
    note += " Prices more than 15% below or 35% above the national median are treated as reporting errors and excluded."
    first = (f"Fuel prices for {len(C):,} Italian comuni and {len(D['provs'])} provinces ({sum(len(c['st']) for c in C.values()):,} stations with a valid self-service or gas price in the last {W} days, {gen}). "
             f"Italy-wide self-service medians: diesel {p3(nat['Gasolio']['med'])} €/L, petrol {p3(nat['Benzina']['med'])} €/L.")
    body = (f"<h1>Fuel prices by comune and province in Italy</h1><p>{e(first)}</p><h2>Comuni A–Z</h2><p>{lnk}</p>"
            "<h2>Provinces (A–Z)</h2>" + table(["Province", "Stations", "Comuni", "Diesel median €/L", "Petrol median €/L"], drows, num_cols=(1, 2, 3, 4)) +
            f'<p class="meta">{e(note)}</p><p><a href="{PRE}">Fuel prices in Italy</a> · {JSONL}</p>' + cite_box(cite) + f'<p class="meta">{srcline}</p>')
    page(PRE + "cities/", f"Fuel prices by comune and province in Italy ({gen})", first[:300], body, gen); n += 1
    for L, chunks in sorted(pages.items()):
        for i, ks in enumerate(chunks):
            rows = [[f'<a href="{cpath(k)}">{e(C[k]["name"])}</a>', C[k]["prov"], len(C[k]["st"]), p3(C[k]["f"]["Gasolio"]["min"]) if "Gasolio" in C[k]["f"] else "–",
                     p3(C[k]["f"]["Benzina"]["min"]) if "Benzina" in C[k]["f"] else "–"] for k in ks]
            pn = " · ".join(f'<a href="{lpath(L, j)}">{j + 1}</a>' for j in range(len(chunks))) if len(chunks) > 1 else ""
            lab = L.upper() if L != "0" else "0-9"
            fp = f"{len(ks):,} comuni starting with {lab} ({gen}); cheapest self-service diesel and petrol per comune, {W}-day window."
            body = (f"<h1>Fuel prices: comuni starting with {e(lab)}{f' (page {i + 1})' if i else ''}</h1><p>{e(fp)}</p>" +
                    table(["Comune", "Prov.", "Stations", "Cheapest diesel €/L", "Cheapest petrol €/L"], rows, num_cols=(1, 2, 3, 4)) +
                    (f"<p>Pages: {pn}</p>" if pn else "") + f'<p>{lnk}</p><p><a href="{PRE}cities/">All provinces</a> · <a href="{PRE}">Fuel prices in Italy</a></p>' +
                    f'<p class="meta">{e(note)}</p>' + cite_box(cite) + f'<p class="meta">{srcline}</p>')
            page(lpath(L, i), f"Fuel prices in Italian comuni starting with {lab}" + (f", page {i + 1}" if i else "") + f" ({gen})", fp[:300], body, gen); n += 1
    return n
