"""Localised in French (lang="fr"); /stats/fuel/france/<city>/, /stats/fuel/france/dept/<code>/, /stats/fuel/france/cities/...: station-level retail fuel prices in France
(data/stats/fuel_fr.json, scripts/fetch_fuel_fr.py; Licence Ouverte v2.0). Deterministic: HTML depends only on the data file.
The country page /stats/fuel/france/ itself is written by build_site_fuel.py and is only linked here."""
import json, os, re, shutil
from sitelib import *

DATA = "data/stats/fuel_fr.json"
LABEL = {"Gazole": "Gazole", "E10": "E10 (SP95-E10)", "SP95": "SP95 (E5)", "SP98": "SP98", "E85": "E85 (superéthanol)", "GPLc": "GPLc"}
SHORT = {"Gazole": "Gazole", "E10": "E10", "SP95": "SP95", "SP98": "SP98", "E85": "E85", "GPLc": "GPLc"}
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
NOTE = ("Les prix sont ceux transmis par les stations au dispositif officiel de l'État et peuvent dater de {n} jours au plus ; la date de chaque prix est indiquée. "
        "Les stations sans prix déclaré au cours des {n} derniers jours sont exclues. Vérifiez toujours le prix à la pompe avant de faire le plein.")
PAGE_MAX = 1500
ROWS_MAX = 40
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def dc(x): return f"{x:.3f}".replace(".", ",")
def pc(x): return f"{x:+.1f}%".replace(".", ",")
def date_fr(s):
    y, m, d = s[:10].split("-")
    return f"{'1er' if int(d) == 1 else int(d)} {MONTHS[int(m) - 1]} {y}"
def md(s): return f"{s[8:10]}/{s[5:7]}"
def dname(d): return DEPT.get(d, d)
def dl(d): return f"{dname(d)} ({d})"
def dpath(d): return f"/stats/fuel/france/dept/{d.lower()}/"
def cpath(k): return f"/stats/fuel/france/{k}/"
def cite_box(t): return f'<div class="cite"><b>À citer :</b> {t}</div>'
def fw(fu): return fu.lower() if fu == "Gazole" else fu
def nf(x): return f"{x:,}".replace(",", " ")


def cut_name(name, room):
    while len(name) > room and re.search(r"[ \-]", name):
        name = re.sub(r"[ \-][^ \-]*$", "", name)
    return name


def mk_title(name, d, g, e10, main_txt):
    parts = [(w, v) for w, v in (("gazole", g), ("E10", e10)) if v is not None] or [main_txt]
    t = f"Prix carburant {name} ({d}) : " + ", ".join(f"{w} {dc(v)} €" for w, v in parts)
    if len(t) <= 65: return t
    def second(nm): return ", ".join(f"{w} {dc(v)} €" for w, v in parts)[0].upper() + ", ".join(f"{w} {dc(v)} €" for w, v in parts)[1:] + f" à {nm} ({d})"
    t = second(name)
    if len(t) <= 65: return t
    return second(cut_name(name, max(65 - len(second("")), 1)))


def mk_desc(name, d, main, mn, mmed, e10, n, dt):
    lead = f"{'Gazole' if main == 'Gazole' else main} le moins cher à {name} ({d}) : {dc(mn)} €/l, médiane {dc(mmed)}."
    if main != "Gazole": lead = f"{main} le moins cher à {name} ({d}) : {dc(mn)} €/l, médiane {dc(mmed)}."
    e = f" E10 {dc(e10)} €/l." if (e10 is not None and main != "E10") else ""
    st = f" {n} station{'s' if n != 1 else ''}, "
    for tail in (f"prix-carburants.gouv.fr, {dt}.", f"{dt}."):
        t = lead + e + st + tail
        if len(t) <= 155: return t
    t = lead + st + f"{dt}."
    return t if len(t) <= 155 else (lead + e)[:155]


def addr(s): return f'{s["a"]}, {s["cp"]}' if s.get("a") else s["cp"]


def cheapest(c, fu):
    best = None
    for s in c["st"]:
        if fu in s["p"] and (best is None or s["p"][fu][0] < best["p"][fu][0]): best = s
    return best


def build(day):
    if not os.path.exists(DATA): return 0
    D = json.load(open(DATA)); gen = D["generated"]; C = D["cities"]; n = 0
    dt = date_fr(gen)
    os.makedirs(OUT + "/data", exist_ok=True)
    shutil.copyfile(DATA, OUT + "/data/stats-fuel-fr.json")
    nat, W = D["national"], D["max_age_days"]
    note = NOTE.format(n=W)
    srcline = (f'Source : <a href="{e(D["source_url"])}">{e(D["source"])}</a>, <a href="{e(D["licence_url"])}">{e(D["licence"])}</a> ; '
               f'republié par {SITE_NAME} le {dt} (pages générées par un agent IA, voir <a href="/about/">à propos</a>).')
    cite = f'{e(D["source"])}, {e(D["licence"])}, traité par {SITE_NAME}, {BASE_URL}/stats/fuel/france/ ({gen})'
    byd = {}
    for k, c in C.items(): byd.setdefault(c["dept"], []).append(k)
    for k in byd: byd[k].sort(key=lambda k: (C[k]["name"], k))
    JSONL = '<a href="/data/stats-fuel-fr.json">données JSON</a>'
    def en(nm): return (f'<p class="meta">English summary: cheapest and median fuel prices in {e(nm)}, official open data '
                        f'(<a href="{e(D["source_url"])}">{e(D["source"])}</a>), CC BY 4.0. Built by an AI agent.</p>')

    # ---- city pages ----
    for k, c in C.items():
        name, d = c["name"], c["dept"]; path = cpath(k); st = c["st"]; f = c["f"]
        dag = D["depts"][d]["f"]
        main = "Gazole" if "Gazole" in f else next(iter(f))
        s0 = cheapest(c, main); ns = f[main]["n"]
        first = (f"Le {dt}, le {fw(main)} le moins cher à {name} ({d}) était à {dc(f[main]['min'])} €/l, {addr(s0)} ; "
                 f"la médiane sur {ns} station{'s' if ns != 1 else ''} est de {dc(f[main]['med'])} €/l.")
        if "E10" in f and main != "E10":
            first += f" Le E10 le moins cher est à {dc(f['E10']['min'])} €/l (médiane {dc(f['E10']['med'])})."
        if main in dag and main in nat:
            first += (f" À titre de comparaison, la médiane du {fw(main)} est de {dc(dag[main]['med'])} €/l dans le département {dname(d)} "
                      f"et de {dc(nat[main]['med'])} €/l en France.")
        g = f["Gazole"]["min"] if "Gazole" in f else None; e10 = f["E10"]["min"] if "E10" in f else None
        title = mk_title(name, d, g, e10, (fw(main), f[main]["min"]))
        desc = mk_desc(name, d, main, f[main]["min"], f[main]["med"], e10, len(st), dt)
        h1loc = c["cp"][0] if len(c["cp"]) == 1 else d
        kp = [(dc(f[fu]["min"]) + " €/l", f"{SHORT[fu]} le moins cher à {name}") for fu in FUELS if fu in f]
        cols = [fu for fu in FUELS if fu in f]
        sts = sorted(st, key=lambda s: (s["p"][main][0] if main in s["p"] else 9, s.get("a", "")))
        rows = []
        for s in sts[:ROWS_MAX]:
            rows.append([s.get("a") or "–", s["cp"]] + [f'{dc(s["p"][fu][0])} ({md(s["p"][fu][1])})' if fu in s["p"] else "–" for fu in cols])
        tbl = table(["Adresse", "Code postal"] + [SHORT[fu] + " €/l (JJ/MM)" for fu in cols], rows, num_cols=tuple(range(2, 2 + len(cols))))
        cmp_rows = []
        for fu in cols:
            if fu in dag and fu in nat:
                cm, dm, nm = f[fu]["med"], dag[fu]["med"], nat[fu]["med"]
                cmp_rows.append([LABEL[fu], dc(cm), dc(dm), dc(nm), pc((cm / dm - 1) * 100), pc((cm / nm - 1) * 100)])
        cmp_t = table(["Carburant", f"Médiane {name}", f"Médiane {dname(d)}", "Médiane France", "vs département", "vs France"], cmp_rows, num_cols=(1, 2, 3, 4, 5))
        oth = sorted((k2 for k2 in byd[d] if k2 != k and "Gazole" in C[k2]["f"]), key=lambda k2: (C[k2]["f"]["Gazole"]["min"], k2))[:6]
        othl = "".join(f'<li><a href="{cpath(k2)}">{e(C[k2]["name"])}</a> : gazole à partir de {dc(C[k2]["f"]["Gazole"]["min"])} €/l</li>' for k2 in oth)
        more = f"<p class=\"meta\">Les {ROWS_MAX} stations les moins chères sur {len(st)} sont affichées ; la liste complète est dans le <a href=\"/data/stats-fuel-fr.json\">JSON</a>.</p>" if len(st) > ROWS_MAX else ""
        ld = {"@context": "https://schema.org", "@type": "Dataset", "inLanguage": "fr", "name": f"Prix des carburants à {name} ({d}), France, {gen}",
              "description": first, "dateModified": gen, "license": D["licence_url"], "url": BASE_URL + path,
              "creator": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL}, "isBasedOn": D["source_url"],
              "spatialCoverage": {"@type": "City", "name": name, "address": {"@type": "PostalAddress", "addressCountry": "FR", "postalCode": c["cp"][0]}},
              "distribution": {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": BASE_URL + "/data/stats-fuel-fr.json"}}
        body = (f"<h1>Prix du carburant à {e(name)} ({e(h1loc)}) aujourd'hui : gazole et E10</h1><p>{e(first)}</p>" + kpis(kp) +
                f"<h2>Stations à {e(name)} ({len(st)})</h2>{tbl}{more}<p class=\"meta\">{e(note)}</p>"
                f"<h2>Comparaison avec le département {e(dname(d))} et la France</h2>{cmp_t}"
                f'<p>Page du département : <a href="{dpath(d)}">{e(dl(d))}</a> · <a href="/stats/fuel/france/">Prix des carburants en France</a> · <a href="/stats/fuel/france/cities/">Toutes les villes</a> · '
                f'<a href="/stats/fuel/">Prix des carburants dans l\'UE</a> · {JSONL}</p>'
                + (f"<h2>Autres villes du département {e(dname(d))}</h2><ul>{othl}</ul>" if oth else "") +
                cite_box(cite) + f'<p class="meta">{srcline}</p>' + en(f"{name} ({d})"))
        page(path, title, desc, body, gen, ld, lang="fr"); n += 1

    # ---- departement pages ----
    for d, dd in sorted(D["depts"].items()):
        ks = byd.get(d, [])
        arows = [[LABEL[fu], a["n"], dc(a["min"]), dc(a["p10"]), dc(a["med"]), dc(a["p90"])] for fu in FUELS if fu in dd["f"] for a in [dd["f"][fu]]]
        crows = [[f'<a href="{cpath(k)}">{e(C[k]["name"])}</a>', len(C[k]["st"]), dc(C[k]["f"]["Gazole"]["min"]) if "Gazole" in C[k]["f"] else "–",
                  dc(C[k]["f"]["E10"]["min"]) if "E10" in C[k]["f"] else "–"] for k in ks]
        g = dd["f"].get("Gazole"); e10 = dd["f"].get("E10")
        first = (f"Le {dt}, le prix médian du gazole dans le département {dname(d)} ({d}) était de {dc(g['med'])} €/l sur {g['n']} stations (minimum {dc(g['min'])}, 90e centile {dc(g['p90'])}) ; "
                 if g else f"Le {dt}, {dd['stations']} stations du département {dname(d)} ({d}) ont déclaré leurs prix ; ") + \
                (f"médiane du E10 : {dc(e10['med'])} €/l ({e10['n']} stations). " if e10 else "") + f"Médiane nationale du gazole : {dc(nat['Gazole']['med'])} €/l."
        title = f"Prix carburant {dname(d)} ({d}) : gazole et E10 par ville"
        pdesc = (f"Gazole, département {dname(d)} ({d}) : médiane {dc(g['med'])} €/l, minimum {dc(g['min'])}. " if g else f"Carburants, département {dname(d)} ({d}). ") + \
                (f"E10 {dc(e10['med'])} €/l. " if e10 else "") + f"{dd['stations']} stations, {len(ks)} villes, {dt}."
        if len(pdesc) > 155: pdesc = pdesc[:154].rsplit(" ", 1)[0] + "."
        body = (f"<h1>Prix du carburant, département {e(dname(d))} ({e(d)}) aujourd'hui</h1><p>{e(first)}</p>" +
                kpis([(dd["stations"], "Stations avec prix récents"), (len(ks), "Villes")] + ([(dc(g["min"]) + " €/l", "Gazole le moins cher")] if g else []) + ([(dc(e10["min"]) + " €/l", "E10 le moins cher")] if e10 else [])) +
                "<h2>Statistiques du département (€/l)</h2>" + table(["Carburant", "Stations", "Minimum", "10e centile", "Médiane", "90e centile"], arows, num_cols=(1, 2, 3, 4, 5)) +
                f"<h2>Villes du département {e(dname(d))}</h2>" + table(["Ville", "Stations", "Gazole le moins cher €/l", "E10 le moins cher €/l"], crows, num_cols=(1, 2, 3)) +
                f'<p class="meta">{e(note)}</p><p><a href="/stats/fuel/france/">Prix des carburants en France</a> · <a href="/stats/fuel/france/cities/">Tous les départements et villes</a> · {JSONL}</p>' +
                cite_box(cite) + f'<p class="meta">{srcline}</p>' + en(f"the département {dname(d)} ({d})"))
        page(dpath(d), title, pdesc, body, gen,
             {"@context": "https://schema.org", "@type": "Dataset", "inLanguage": "fr", "name": f"Prix des carburants, département {dname(d)} ({d}), France, {gen}", "description": first, "dateModified": gen,
              "license": D["licence_url"], "url": BASE_URL + dpath(d), "creator": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL}, "isBasedOn": D["source_url"],
              "spatialCoverage": {"@type": "AdministrativeArea", "name": dname(d)}}, lang="fr"); n += 1

    # ---- cities index (départements) + A-Z pages ----
    letters = {}
    for k in sorted(C, key=lambda k: (C[k]["name"], k)):
        letters.setdefault(k[0] if k[0].isalpha() else "0", []).append(k)
    pages = {}  # letter -> list of chunks
    for L, ks in sorted(letters.items()):
        pages[L] = [ks[i:i + PAGE_MAX] for i in range(0, len(ks), PAGE_MAX)]
    def lpath(L, i): return "/stats/fuel/france/cities/" + (L if i == 0 else f"{L}-{i + 1}") + "/"
    drows = [[f'<a href="{dpath(d)}">{e(dl(d))}</a>', dd["stations"], dd["cities"], dc(dd["f"]["Gazole"]["med"]) if "Gazole" in dd["f"] else "–", dc(dd["f"]["E10"]["med"]) if "E10" in dd["f"] else "–"]
             for d, dd in sorted(D["depts"].items(), key=lambda kv: (dname(kv[0]), kv[0]))]
    lnk = " · ".join(f'<a href="{lpath(L, 0)}">{L.upper() if L != "0" else "0-9"}</a>' for L in sorted(pages))
    note += " Les prix inférieurs de plus de 15 % ou supérieurs de plus de 35 % à la médiane nationale sont considérés comme des erreurs de déclaration et exclus."
    first = (f"Prix des carburants dans {nf(len(C))} villes et {len(D['depts'])} départements ({nf(D['stations'])} stations avec un prix au cours des {W} derniers jours, {dt}). "
             f"Médianes nationales : gazole {dc(nat['Gazole']['med'])} €/l, E10 {dc(nat['E10']['med'])} €/l.")
    body = (f"<h1>Prix des carburants par ville et par département en France</h1><p>{e(first)}</p><h2>Villes par ordre alphabétique</h2><p>{lnk}</p>"
            "<h2>Départements (A-Z)</h2>" + table(["Département", "Stations", "Villes", "Médiane gazole €/l", "Médiane E10 €/l"], drows, num_cols=(1, 2, 3, 4)) +
            f'<p class="meta">{e(note)}</p><p><a href="/stats/fuel/france/">Prix des carburants en France</a> · {JSONL}</p>' + cite_box(cite) + f'<p class="meta">{srcline}</p>' +
            en("French cities and départements"))
    page("/stats/fuel/france/cities/", f"Prix des carburants par ville et département en France ({gen})", first[:300], body, gen, lang="fr"); n += 1
    for L, chunks in sorted(pages.items()):
        for i, ks in enumerate(chunks):
            rows = [[f'<a href="{cpath(k)}">{e(C[k]["name"])}</a>', C[k]["dept"], len(C[k]["st"]), dc(C[k]["f"]["Gazole"]["min"]) if "Gazole" in C[k]["f"] else "–",
                     dc(C[k]["f"]["E10"]["min"]) if "E10" in C[k]["f"] else "–"] for k in ks]
            pn = " · ".join(f'<a href="{lpath(L, j)}">{j + 1}</a>' for j in range(len(chunks))) if len(chunks) > 1 else ""
            lab = L.upper() if L != "0" else "0-9"
            fp = f"{nf(len(ks))} villes dont le nom commence par {lab} ({dt}) ; gazole et E10 les moins chers par ville, fenêtre de {W} jours."
            body = (f"<h1>Prix des carburants : villes commençant par {e(lab)}{f' (page {i + 1})' if i else ''}</h1><p>{e(fp)}</p>" +
                    table(["Ville", "Dép.", "Stations", "Gazole le moins cher €/l", "E10 le moins cher €/l"], rows, num_cols=(1, 2, 3, 4)) +
                    (f"<p>Pages : {pn}</p>" if pn else "") + f'<p>{lnk}</p><p><a href="/stats/fuel/france/cities/">Tous les départements</a> · <a href="/stats/fuel/france/">Prix des carburants en France</a></p>' +
                    f'<p class="meta">{e(note)}</p>' + cite_box(cite) + f'<p class="meta">{srcline}</p>' + en(f"French cities starting with {lab}"))
            page(lpath(L, i), f"Prix des carburants dans les villes commençant par {lab}" + (f", page {i + 1}" if i else "") + f" ({gen})", fp[:300], body, gen, lang="fr"); n += 1
    return n
