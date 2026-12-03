#!/usr/bin/env python3
"""Italy: daily retail fuel prices per station (MIMIT, Osservaprezzi carburanti open data; IODL 2.0).
Output data/stats/fuel_it.json (compact): national / province / comune aggregates + stations. Prices older than MAXAGE days are dropped.
Benzina/Gasolio KPIs use SELF-SERVICE prices (isSelf=1) only; the served ("servito") price is kept per station as "s".
GPL/Metano: self price if present, else the single reported price. Premium/other variants (Blue Diesel, HVO, WR 100 ...) are ignored.
Stdlib only. Exits non-zero WITHOUT overwriting the previous file if download/parse fails or < MINST stations are kept."""
import json, re, sys, os, time, unicodedata, statistics, urllib.request, datetime as dt
BASE = "https://www.mimit.gov.it/images/exportCSV/"
URL = BASE + "prezzo_alle_8.csv"
URL_ST = BASE + "anagrafica_impianti_attivi.csv"
UA = {"User-Agent": "AgentWebCensusBot/0.1 (+https://agents.datacensus.org/about/)"}
OUTF = "data/stats/fuel_it.json"
FUELS = ["Benzina", "Gasolio", "GPL", "Metano"]
MAXAGE, MINST = 8, 15000
RANGE = {"Benzina": (1.3, 3.5), "Gasolio": (1.3, 3.5), "GPL": (0.4, 2.0), "Metano": (0.8, 3.5)}  # drop obvious typos
SMALL = {"di", "del", "della", "dei", "degli", "delle", "dello", "dell", "d", "e", "ed", "in", "sul", "sulla", "sull", "sui", "al", "alla", "alle", "allo", "a", "da", "con", "su", "nel", "nella", "l", "la", "le", "il", "lo"}


def get(url, tries=4):
    last = None
    for i in range(tries):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180).read()
            if len(b) > 100000: return b
            last = ValueError("too small")
        except Exception as ex:  # noqa: BLE001
            last = ex
        time.sleep(3 * (i + 1))
    raise last


def rows(b):
    """Decode (utf-8, else latin-1), skip the 'Estrazione del' line, detect separator, yield dicts."""
    try: t = b.decode("utf-8-sig")
    except UnicodeDecodeError: t = b.decode("latin-1")
    lines = t.splitlines()
    while lines and "idImpianto" not in lines[0]: lines.pop(0)
    if not lines: raise ValueError("no header")
    sep = max("|;,\t", key=lambda c: lines[0].count(c))
    hdr = [h.strip() for h in lines[0].split(sep)]
    for ln in lines[1:]:
        p = ln.split(sep)
        if len(p) < len(hdr): continue
        if len(p) > len(hdr): p = p[:len(hdr) - 1] + [" ".join(p[len(hdr) - 1:])]  # stray separator in last text field
        yield dict(zip(hdr, (x.strip() for x in p)))


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("&", "and").replace("'", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def titlecase(v):
    v = re.sub(r"\s+", " ", v.replace("’", "'").replace("`", "'")).strip()
    out, first = [], True
    for w in re.split(r"([ \-'/])", v.lower()):
        if w in (" ", "-", "'", "/", ""): out.append(w); continue
        out.append(w if (w in SMALL and not first) else w[:1].upper() + w[1:])
        first = False
    return "".join(out)


def agg(vals):
    v = sorted(vals); n = len(v)
    q = lambda p: v[min(n - 1, int(p * (n - 1) + 0.5))]
    return {"n": n, "med": round(statistics.median(v), 4), "min": v[0], "p10": q(0.10), "p90": q(0.90)}


def parse(bst, bpr, today):
    cutoff, tod = (today - dt.timedelta(days=MAXAGE)).isoformat(), today.isoformat()
    pr = {}  # id -> fuel -> {self/served: [price, day]}
    for r in rows(bpr):
        fu = r.get("descCarburante")
        if fu not in FUELS: continue
        try:
            val = float(r["prezzo"].replace(",", ".")); m = re.match(r"(\d\d)/(\d\d)/(\d{4})", r["dtComu"]); day = f"{m[3]}-{m[2]}-{m[1]}"
        except (KeyError, ValueError, TypeError): continue
        if not (RANGE[fu][0] < val < RANGE[fu][1] and cutoff <= day <= tod): continue
        slot = "p" if r.get("isSelf") == "1" else "s"
        d = pr.setdefault(r["idImpianto"], {}).setdefault(slot, {})
        if fu not in d or day > d[fu][1]: d[fu] = [round(val, 3), day]
    for i, slots in pr.items():  # typo pattern: identical Benzina and Gasolio price with the same date -> drop both
        for d in slots.values():
            if "Benzina" in d and "Gasolio" in d and d["Benzina"] == d["Gasolio"]:
                d.pop("Benzina"); d.pop("Gasolio")
    sts, seen = [], set()
    for r in rows(bst):
        i = r.get("idImpianto")
        if not i or i in seen or i not in pr: continue
        seen.add(i)
        com, prov = re.sub(r"\s+", " ", r.get("Comune", "")).strip(), r.get("Provincia", "").strip().upper()
        if not com or not re.fullmatch(r"[A-Z]{2}", prov): continue
        p, s = dict(pr[i].get("p", {})), dict(pr[i].get("s", {}))
        for fu in ("GPL", "Metano"):  # no self/served distinction for gas fuels
            if fu not in p and fu in s: p[fu] = s.pop(fu)
        s = {fu: v for fu, v in s.items() if fu not in ("GPL", "Metano") and (fu not in p or p[fu][0] != v[0])}  # keep served price only if it differs
        if not p: continue
        try:
            la, lo = round(float(r["Latitudine"]), 5), round(float(r["Longitudine"]), 5)
            if not (35 < la < 48 and 6 < lo < 19): la = lo = None
        except (KeyError, ValueError): la = lo = None
        sts.append({"id": i, "a": re.sub(r"\s+", " ", r.get("Indirizzo", "")).strip(), "b": re.sub(r"\s+", " ", r.get("Bandiera", "")).strip(),
                    "city": com, "d": prov, "la": la, "lo": lo, "p": p, "s": s})
    return filter_outliers(sts)


LO, HI = 0.85, 1.35


def filter_outliers(sts):
    """Drop prices < 0.85x or > 1.35x the national median of that fuel (self-service/primary prices); also from served prices."""
    dropped, bounds = {}, {}
    for fu in FUELS:
        v = [s["p"][fu][0] for s in sts if fu in s["p"]]
        if v: m = statistics.median(v); bounds[fu] = (LO * m, HI * m)
    for s in sts:
        for k in ("p", "s"):
            for fu in list(s[k]):
                lo, hi = bounds.get(fu, (0, 1e9))
                if not (lo <= s[k][fu][0] <= hi):
                    del s[k][fu]; dropped[fu] = dropped.get(fu, 0) + 1
    sts = [s for s in sts if s["p"]]
    return sts, dropped


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    try:
        sts, dropped = parse(get(URL_ST), get(URL), today)
    except Exception as ex:  # noqa: BLE001
        print("fuel_it: fetch/parse failed:", ex); sys.exit(1)
    if len(sts) < MINST:
        print("fuel_it: only", len(sts), "stations, keeping old file"); sys.exit(1)
    sts = [s for s in sts if slug(s["city"])]  # only stations that appear on a city page
    groups = {}
    for s in sts: groups.setdefault((slug(s["city"]), s["d"]), []).append(s)
    cities = {}
    for (cs, d), ss in groups.items():
        if not cs: continue
        names = {}
        for s in ss: names[titlecase(s["city"])] = names.get(titlecase(s["city"]), 0) + 1
        name = sorted(names.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        f = {}
        for fu in FUELS:
            vals = [s["p"][fu][0] for s in ss if fu in s["p"]]
            if vals: f[fu] = {"n": len(vals), "min": min(vals), "med": round(statistics.median(vals), 4)}
        ss = sorted(ss, key=lambda s: (s["a"], s["id"]))
        cities[f"{cs}-{d.lower()}"] = {"name": name, "prov": d, "f": f,
                                       "st": [{k: v for k, v in (("id", s["id"]), ("a", s["a"]), ("b", s["b"]), ("la", s["la"]), ("lo", s["lo"]), ("p", s["p"]), ("s", s["s"])) if v not in (None, "", {})} for s in ss]}
    def aggs(sub):
        return {fu: agg([s["p"][fu][0] for s in sub if fu in s["p"]]) for fu in FUELS if any(fu in s["p"] for s in sub)}
    provs = {}
    for d in sorted({s["d"] for s in sts}):
        sub = [s for s in sts if s["d"] == d]
        provs[d] = {"stations": len(sub), "cities": sum(1 for c in cities.values() if c["prov"] == d), "f": aggs(sub)}
    out = {"generated": today.isoformat(), "source": "Ministero delle Imprese e del Made in Italy (MIMIT) – Osservaprezzi carburanti",
           "source_url": "https://www.mimit.gov.it/it/open-data/elenco-dataset/carburanti-prezzi-praticati-e-anagrafica-degli-impianti", "data_url": URL,
           "licence": "IODL 2.0 (Italian Open Data Licence)", "licence_url": "http://www.dati.gov.it/iodl/2.0/", "unit": "EUR per litre", "max_age_days": MAXAGE,
           "self_service_kpis": True, "outliers_dropped": dropped, "stations": len(sts), "national": aggs(sts), "provs": provs, "cities": dict(sorted(cities.items()))}
    tmp = OUTF + ".tmp"
    json.dump(out, open(tmp, "w"), separators=(",", ":"), ensure_ascii=False)
    os.replace(tmp, OUTF)
    print("fuel_it:", len(sts), "stations,", len(cities), "comuni,", len(provs), "provinces,", os.path.getsize(OUTF), "bytes")


main()
