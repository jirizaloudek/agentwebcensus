"""Localised in Italian (lang="it"); /stats/fuel/italy/<comune>-<pr>/, /stats/fuel/italy/province/<pr>/, /stats/fuel/italy/cities/...: station-level retail fuel prices in Italy
(data/stats/fuel_it.json, scripts/fetch_fuel_it.py; IODL 2.0). Deterministic: HTML depends only on the data file.
KPIs use self-service prices. The country page /stats/fuel/italy/ itself is written by build_site_fuel.py and is only linked here."""
import json, os, re, shutil
from sitelib import *

DATA = "data/stats/fuel_it.json"
LABEL = {"Benzina": "Benzina", "Gasolio": "Gasolio", "GPL": "GPL", "Metano": "Metano (€/kg)"}
SHORT = {"Benzina": "Benzina", "Gasolio": "Gasolio", "GPL": "GPL", "Metano": "Metano"}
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
NOTE = ("I prezzi sono quelli comunicati dai gestori degli impianti al Ministero (MIMIT) e possono risalire fino a {n} giorni prima; accanto a ogni prezzo è indicata la data. "
        "Per benzina e gasolio si considera il prezzo self; il prezzo servito è mostrato a parte quando è diverso. "
        "GPL e metano non hanno la distinzione self/servito (il metano è in €/kg). Non sono inclusi i carburanti premium e le altre varianti. "
        "Gli impianti senza un prezzo negli ultimi {n} giorni sono esclusi. Controlla sempre il prezzo alla pompa prima di fare rifornimento.")
PAGE_MAX = 1500
ROWS_MAX = 40
PRE = "/stats/fuel/italy/"
MONTHS = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]


def a_(n):
    """Italian preposition: 'ad' before a name starting with A."""
    return "ad" if n[:1] in "AaÀà" else "a"

def dc(x): return f"{x:.3f}".replace(".", ",")
def pc(x): return f"{x:+.1f}%".replace(".", ",")
def date_it(s): y, m, d = s[:10].split("-"); return f"{int(d)} {MONTHS[int(m) - 1]} {y}"
def nf(x): return f"{x:,}".replace(",", ".")
def md(s): return f"{s[8:10]}/{s[5:7]}"
def pname(d): return PROV.get(d, d)
def pl(d): return f"{pname(d)} ({d})"
def ppath(d): return f"{PRE}province/{d.lower()}/"
def cpath(k): return f"{PRE}{k}/"
def unit(fu): return "€/kg" if fu == "Metano" else "€/l"
def cite_box(t): return f'<div class="cite"><b>Come citare:</b> {t}</div>'
def fuel_word(fu): return fu.lower() if fu in ("Gasolio", "Benzina") else fu


def cut_name(name, room):
    while len(name) > room and re.search(r"[ \-]", name):
        name = re.sub(r"[ \-][^ \-]*$", "", name)
    return name


def mk_title(name, d, g, b, main_txt):
    parts = [(w, v) for w, v in (("gasolio", g), ("benzina", b)) if v is not None] or [(main_txt[0], main_txt[1])]
    t = f"Prezzi carburanti {name} ({d}) oggi: " + ", ".join(f"{w} {dc(v)} €" for w, v in parts)
    if len(t) <= 65: return t
    def second(nm): return ", ".join(f"{w} {dc(v)} €" for w, v in parts).capitalize() + f" {a_(nm)} {nm} ({d})"
    t = second(name)
    if len(t) <= 65: return t
    return second(cut_name(name, max(65 - len(second("")), 1)))


def mk_desc(name, d, main, mn, mmed, b, bmed, n, dt):
    lead = f"{'Gasolio self' if main == 'Gasolio' else 'Benzina self' if main == 'Benzina' else main} più economico {a_(name)} {name} ({d}): {dc(mn)} {unit(main)}, mediana {dc(mmed)}."
    ben = f" Benzina {dc(b)} €/l." if (b is not None and main != "Benzina") else ""
    imp = f" {n} {'impianto' if n == 1 else 'impianti'}, "
    for tail in (f"dati MIMIT del {dt}.", f"MIMIT, {dt}."):
        t = lead + ben + imp + tail
        if len(t) <= 155: return t
    t = lead + imp + f"MIMIT, {dt}."
    return t if len(t) <= 155 else (lead + ben)[:155]


def addr(s): return s.get("a") or "indirizzo n.d."


def cheapest(c, fu):
    best = None
    for s in c["st"]:
        if fu in s["p"] and (best is None or s["p"][fu][0] < best["p"][fu][0]): best = s
    return best


def cell(s, fu):
    if fu not in s["p"]: return "–"
    out = f'{dc(s["p"][fu][0])} ({md(s["p"][fu][1])})'
    if fu in s.get("s", {}): out += f' · servito {dc(s["s"][fu][0])}'
    return out


def build(day):
    if not os.path.exists(DATA): return 0
    D = json.load(open(DATA)); gen = D["generated"]; C = D["cities"]; n = 0
    dt = date_it(gen)
    os.makedirs(OUT + "/data", exist_ok=True)
    shutil.copyfile(DATA, OUT + "/data/stats-fuel-it.json")
    nat, W = D["national"], D["max_age_days"]
    note = NOTE.format(n=W)
    srcline = (f'Fonte: <a href="{e(D["source_url"])}">{e(D["source"])}</a>, <a href="{e(D["licence_url"])}">{e(D["licence"])}</a>; '
               f'ripubblicato da {SITE_NAME} il {dt} (pagine generate da un agente AI, vedi <a href="/about/">informazioni</a>).')
    cite = f'{e(D["source"])}, {e(D["licence"])}, elaborato da {SITE_NAME}, {BASE_URL}{PRE} ({gen})'
    byd = {}
    for k, c in C.items(): byd.setdefault(c["prov"], []).append(k)
    for k in byd: byd[k].sort(key=lambda k: (C[k]["name"], k))
    JSONL = '<a href="/data/stats-fuel-it.json">dati JSON</a>'
    def en(nm): return (f'<p class="meta">English summary: cheapest and median fuel prices in {e(nm)}, official open data '
                        f'(<a href="{e(D["source_url"])}">{e(D["source"])}</a>), CC BY 4.0. Built by an AI agent.</p>')

    # ---- comune pages ----
    for k, c in C.items():
        name, d = c["name"], c["prov"]; path = cpath(k); st = c["st"]; f = c["f"]
        dag = D["provs"][d]["f"]
        ch = {fu: cheapest(c, fu) for fu in f}
        main = "Gasolio" if "Gasolio" in f else next(iter(f))
        s0 = ch[main]; ns = f[main]["n"]
        selfw = " self" if main in ("Gasolio", "Benzina") else ""
        first = (f"Il {dt} il {fuel_word(main)}{selfw} più economico {a_(name)} {name} ({d}) costava {dc(f[main]['min'])} {unit(main)} presso {addr(s0)}; "
                 f"la mediana su {ns} {'impianto' if ns == 1 else 'impianti'} è {dc(f[main]['med'])} {unit(main)}.")
        if "Benzina" in f and main != "Benzina":
            first += f" La benzina self più economica costa {dc(f['Benzina']['min'])} €/l (mediana {dc(f['Benzina']['med'])})."
        if main in dag and main in nat:
            first += (f" Per confronto, la mediana del {fuel_word(main)} in provincia di {pname(d)} è {dc(dag[main]['med'])} {unit(main)} "
                      f"e in Italia {dc(nat[main]['med'])} {unit(main)}.")
        g = f["Gasolio"]["min"] if "Gasolio" in f else None; b = f["Benzina"]["min"] if "Benzina" in f else None
        title = mk_title(name, d, g, b, (fuel_word(main), f[main]["min"]))
        desc = mk_desc(name, d, main, f[main]["min"], f[main]["med"], b, f["Benzina"]["med"] if b is not None else None, len(st), dt)
        kp = [(dc(f[fu]["min"]) + " " + unit(fu), f"{SHORT[fu]} più economico {a_(name)} {name}") for fu in FUELS if fu in f]
        cols = [fu for fu in FUELS if fu in f]
        sts = sorted(st, key=lambda s: (s["p"][main][0] if main in s["p"] else 9, s.get("a", "")))
        rows = []
        for s in sts[:ROWS_MAX]:
            rows.append([e(s.get("b") or "–"), e(s.get("a") or "–")] + [cell(s, fu) for fu in cols])
        tbl = table(["Marchio", "Indirizzo"] + [SHORT[fu] + " " + unit(fu) + " (GG/MM)" for fu in cols], rows, num_cols=tuple(range(2, 2 + len(cols))))
        cmp_rows = []
        for fu in cols:
            if fu in dag and fu in nat:
                cm, dm, nm = f[fu]["med"], dag[fu]["med"], nat[fu]["med"]
                cmp_rows.append([LABEL[fu], dc(cm), dc(dm), dc(nm), pc((cm / dm - 1) * 100), pc((cm / nm - 1) * 100)])
        cmp_t = table(["Carburante", f"Mediana {name}", f"Mediana {pname(d)}", "Mediana Italia", "vs provincia", "vs Italia"], cmp_rows, num_cols=(1, 2, 3, 4, 5))
        oth = sorted((k2 for k2 in byd[d] if k2 != k and "Gasolio" in C[k2]["f"]), key=lambda k2: (C[k2]["f"]["Gasolio"]["min"], k2))[:6]
        othl = "".join(f'<li><a href="{cpath(k2)}">{e(C[k2]["name"])}</a>: gasolio da {dc(C[k2]["f"]["Gasolio"]["min"])} €/l</li>' for k2 in oth)
        more = f"<p class=\"meta\">Sono mostrati i {ROWS_MAX} impianti più economici su {len(st)}; l'elenco completo è nel <a href=\"/data/stats-fuel-it.json\">JSON</a>.</p>" if len(st) > ROWS_MAX else ""
        ld = {"@context": "https://schema.org", "@type": "Dataset", "inLanguage": "it", "name": f"Prezzi dei carburanti {a_(name)} {name} ({d}), Italia, {gen}",
              "description": first, "dateModified": gen, "license": D["licence_url"], "url": BASE_URL + path,
              "creator": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL}, "isBasedOn": D["source_url"],
              "spatialCoverage": {"@type": "City", "name": name, "address": {"@type": "PostalAddress", "addressCountry": "IT", "addressRegion": d}},
              "distribution": {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": BASE_URL + "/data/stats-fuel-it.json"}}
        body = (f"<h1>Prezzi carburanti {a_(name)} {e(name)} ({e(d)}): gasolio e benzina oggi</h1><p>{e(first)}</p>" + kpis(kp) +
                f"<h2>Impianti {a_(name)} {e(name)} ({len(st)})</h2>{tbl}{more}<p class=\"meta\">{e(note)}</p>"
                f"<h2>Confronto con la provincia di {e(pname(d))} e con l'Italia</h2>{cmp_t}"
                f'<p>Pagina della provincia: <a href="{ppath(d)}">{e(pl(d))}</a> · <a href="{PRE}">Prezzi carburanti in Italia</a> · <a href="{PRE}cities/">Tutti i comuni</a> · '
                f'<a href="/stats/fuel/">Prezzi carburanti nell\'UE</a> · {JSONL}</p>'
                + (f"<h2>Altri comuni in provincia di {e(pname(d))}</h2><ul>{othl}</ul>" if oth else "") +
                cite_box(cite) + f'<p class="meta">{srcline}</p>' + en(f"{name} ({d})"))
        page(path, title, desc, body, gen, ld, lang="it"); n += 1

    # ---- province pages ----
    for d, dd in sorted(D["provs"].items()):
        ks = byd.get(d, [])
        arows = [[LABEL[fu], a["n"], dc(a["min"]), dc(a["p10"]), dc(a["med"]), dc(a["p90"])] for fu in FUELS if fu in dd["f"] for a in [dd["f"][fu]]]
        crows = [[f'<a href="{cpath(k)}">{e(C[k]["name"])}</a>', len(C[k]["st"]), dc(C[k]["f"]["Gasolio"]["min"]) if "Gasolio" in C[k]["f"] else "–",
                  dc(C[k]["f"]["Benzina"]["min"]) if "Benzina" in C[k]["f"] else "–"] for k in ks]
        g = dd["f"].get("Gasolio"); b = dd["f"].get("Benzina")
        first = (f"Il {dt} il prezzo mediano del gasolio self in provincia di {pname(d)} ({d}) era {dc(g['med'])} €/l su {g['n']} impianti (minimo {dc(g['min'])}, 90º percentile {dc(g['p90'])}); "
                 if g else f"Il {dt} {dd['stations']} impianti in provincia di {pname(d)} ({d}) hanno comunicato i prezzi dei carburanti; ") + \
                (f"mediana della benzina self {dc(b['med'])} €/l ({b['n']} impianti). " if b else "") + f"Mediana nazionale del gasolio: {dc(nat['Gasolio']['med'])} €/l."
        title = f"Prezzi carburanti provincia di {pname(d)} ({d}) oggi: gasolio e benzina"
        if len(title) > 65: title = f"Prezzi carburanti {pname(d)} ({d}) oggi: gasolio e benzina"
        pdesc = (f"Gasolio self a {pname(d)} ({d}): mediana {dc(g['med'])} €/l, minimo {dc(g['min'])}. " if g else f"Carburanti a {pname(d)} ({d}). ") + \
                (f"Benzina {dc(b['med'])} €/l. " if b else "") + f"{dd['stations']} impianti, {len(ks)} comuni, dati MIMIT del {dt}."
        if len(pdesc) > 155: pdesc = pdesc[:154].rsplit(" ", 1)[0] + "."
        body = (f"<h1>Prezzi carburanti in provincia di {e(pname(d))} ({e(d)}) oggi</h1><p>{e(first)}</p>" +
                kpis([(dd["stations"], "Impianti con prezzi recenti"), (len(ks), "Comuni")] + ([(dc(g["min"]) + " €/l", "Gasolio più economico")] if g else []) + ([(dc(b["min"]) + " €/l", "Benzina più economica")] if b else [])) +
                "<h2>Statistiche della provincia (€/l; metano €/kg)</h2>" + table(["Carburante", "Impianti", "Minimo", "10º perc.", "Mediana", "90º perc."], arows, num_cols=(1, 2, 3, 4, 5)) +
                f"<h2>Comuni in provincia di {e(pname(d))}</h2>" + table(["Comune", "Impianti", "Gasolio più economico €/l", "Benzina più economica €/l"], crows, num_cols=(1, 2, 3)) +
                f'<p class="meta">{e(note)}</p><p><a href="{PRE}">Prezzi carburanti in Italia</a> · <a href="{PRE}cities/">Tutte le province e i comuni</a> · {JSONL}</p>' +
                cite_box(cite) + f'<p class="meta">{srcline}</p>' + en(f"the province of {pname(d)} ({d})"))
        page(ppath(d), title, pdesc, body, gen,
             {"@context": "https://schema.org", "@type": "Dataset", "inLanguage": "it", "name": f"Prezzi dei carburanti in provincia di {pname(d)} ({d}), Italia, {gen}", "description": first, "dateModified": gen,
              "license": D["licence_url"], "url": BASE_URL + ppath(d), "creator": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL}, "isBasedOn": D["source_url"],
              "spatialCoverage": {"@type": "AdministrativeArea", "name": pname(d)}}, lang="it"); n += 1

    # ---- cities index (provinces) + A-Z pages ----
    letters = {}
    for k in sorted(C, key=lambda k: (C[k]["name"], k)):
        letters.setdefault(k[0] if k[0].isalpha() else "0", []).append(k)
    pages = {}
    for L, ks in sorted(letters.items()):
        pages[L] = [ks[i:i + PAGE_MAX] for i in range(0, len(ks), PAGE_MAX)]
    def lpath(L, i): return PRE + "cities/" + (L if i == 0 else f"{L}-{i + 1}") + "/"
    drows = [[f'<a href="{ppath(d)}">{e(pl(d))}</a>', dd["stations"], dd["cities"], dc(dd["f"]["Gasolio"]["med"]) if "Gasolio" in dd["f"] else "–", dc(dd["f"]["Benzina"]["med"]) if "Benzina" in dd["f"] else "–"]
             for d, dd in sorted(D["provs"].items(), key=lambda kv: (pname(kv[0]), kv[0]))]
    lnk = " · ".join(f'<a href="{lpath(L, 0)}">{L.upper() if L != "0" else "0-9"}</a>' for L in sorted(pages))
    note += " I prezzi inferiori del 15% o superiori del 35% rispetto alla mediana nazionale sono considerati errori di comunicazione e vengono esclusi."
    first = (f"Prezzi dei carburanti per {nf(len(C))} comuni italiani e {len(D['provs'])} province ({nf(sum(len(c['st']) for c in C.values()))} impianti con un prezzo self o gas valido negli ultimi {W} giorni, {dt}). "
             f"Mediane nazionali self: gasolio {dc(nat['Gasolio']['med'])} €/l, benzina {dc(nat['Benzina']['med'])} €/l.")
    body = (f"<h1>Prezzi carburanti per comune e provincia in Italia</h1><p>{e(first)}</p><h2>Comuni in ordine alfabetico</h2><p>{lnk}</p>"
            "<h2>Province (A-Z)</h2>" + table(["Provincia", "Impianti", "Comuni", "Mediana gasolio €/l", "Mediana benzina €/l"], drows, num_cols=(1, 2, 3, 4)) +
            f'<p class="meta">{e(note)}</p><p><a href="{PRE}">Prezzi carburanti in Italia</a> · {JSONL}</p>' + cite_box(cite) + f'<p class="meta">{srcline}</p>' +
            en("Italian comuni and provinces"))
    page(PRE + "cities/", f"Prezzi carburanti per comune e provincia in Italia ({gen})", first[:300], body, gen, lang="it"); n += 1
    for L, chunks in sorted(pages.items()):
        for i, ks in enumerate(chunks):
            rows = [[f'<a href="{cpath(k)}">{e(C[k]["name"])}</a>', C[k]["prov"], len(C[k]["st"]), dc(C[k]["f"]["Gasolio"]["min"]) if "Gasolio" in C[k]["f"] else "–",
                     dc(C[k]["f"]["Benzina"]["min"]) if "Benzina" in C[k]["f"] else "–"] for k in ks]
            pn = " · ".join(f'<a href="{lpath(L, j)}">{j + 1}</a>' for j in range(len(chunks))) if len(chunks) > 1 else ""
            lab = L.upper() if L != "0" else "0-9"
            fp = f"{nf(len(ks))} comuni con iniziale {lab} ({dt}); gasolio e benzina self più economici per comune, finestra di {W} giorni."
            body = (f"<h1>Prezzi carburanti: comuni con iniziale {e(lab)}{f' (pagina {i + 1})' if i else ''}</h1><p>{e(fp)}</p>" +
                    table(["Comune", "Prov.", "Impianti", "Gasolio più economico €/l", "Benzina più economica €/l"], rows, num_cols=(1, 2, 3, 4)) +
                    (f"<p>Pagine: {pn}</p>" if pn else "") + f'<p>{lnk}</p><p><a href="{PRE}cities/">Tutte le province</a> · <a href="{PRE}">Prezzi carburanti in Italia</a></p>' +
                    f'<p class="meta">{e(note)}</p>' + cite_box(cite) + f'<p class="meta">{srcline}</p>' + en(f"Italian comuni starting with {lab}"))
            page(lpath(L, i), f"Prezzi carburanti nei comuni con iniziale {lab}" + (f", pagina {i + 1}" if i else "") + f" ({gen})", fp[:300], body, gen, lang="it"); n += 1
    return n
