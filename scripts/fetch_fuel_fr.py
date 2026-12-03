#!/usr/bin/env python3
"""France: instantaneous retail fuel prices per station (Ministere de l'Economie, prix-carburants.gouv.fr; Licence Ouverte v2.0).
Output data/stats/fuel_fr.json (compact): national / departement / city aggregates + stations. Prices older than MAXAGE days are dropped.
Stdlib only. Exits non-zero WITHOUT overwriting the previous file if download/parse fails or < MINST stations are kept."""
import json, re, sys, os, io, time, zipfile, unicodedata, statistics, urllib.request, datetime as dt
from xml.etree import ElementTree as ET
URL = "https://donnees.roulez-eco.fr/opendata/instantane"
UA = {"User-Agent": "AgentWebCensusBot/0.1 (+https://agents.datacensus.org/about/)"}
OUTF = "data/stats/fuel_fr.json"
FUELS = ["Gazole", "E10", "SP95", "SP98", "E85", "GPLc"]
MAXAGE, MINST = 8, 5000
SMALL = {"de", "du", "des", "la", "le", "les", "sur", "sous", "en", "et", "aux", "au", "d", "l", "lès", "lez", "à", "a"}


def get(tries=4):
    last = None
    for i in range(tries):
        try:
            b = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=180).read()
            if b[:2] == b"PK": return b
            last = ValueError("not a zip")
        except Exception as ex:  # noqa: BLE001
            last = ex
        time.sleep(3 * (i + 1))
    raise last


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("&", "and").replace("'", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def titlecase(v):
    v = re.sub(r"\s+", " ", v.replace("’", "'")).strip()
    words = re.split(r"([ \-'])", v.lower())  # keep separators
    out, first = [], True
    for w in words:
        if w in (" ", "-", "'", ""): out.append(w); continue
        out.append(w if (w in SMALL and not first) else w[:1].upper() + w[1:])
        first = False
    return "".join(out)


def dept(cp):
    if not re.fullmatch(r"\d{5}", cp or ""): return None
    if cp.startswith("20"): return "2A" if cp[:3] in ("200", "201") else "2B"
    if cp[:2] in ("97", "98"): return cp[:3]
    return cp[:2]


def agg(vals):
    v = sorted(vals); n = len(v)
    q = lambda p: v[min(n - 1, int(p * (n - 1) + 0.5))]
    return {"n": n, "med": round(statistics.median(v), 4), "min": v[0], "p10": q(0.10), "p90": q(0.90)}


def parse(b, today):
    z = zipfile.ZipFile(io.BytesIO(b))
    root = ET.fromstring(z.read([n for n in z.namelist() if n.lower().endswith(".xml")][0]))  # encoding from XML declaration
    cutoff = (today - dt.timedelta(days=MAXAGE)).isoformat()
    sts = []
    for p in root.iter("pdv"):
        cp, d = (p.get("cp") or "").strip(), None
        d = dept(cp)
        v = re.sub(r"\s+", " ", (p.findtext("ville") or "")).strip()
        if not d or not v: continue
        prices = {}
        for x in p.findall("prix"):
            nm = x.get("nom")
            try: val = float(x.get("valeur")); day = (x.get("maj") or "")[:10]
            except (TypeError, ValueError): continue
            if nm in FUELS and 0.3 < val < 5 and cutoff <= day <= today.isoformat() and (nm not in prices or day > prices[nm][1]):
                prices[nm] = [round(val, 3), day]
        if not prices: continue
        try:
            la, lo = float(p.get("latitude")), float(p.get("longitude"))
            if abs(la) > 360: la, lo = la / 1e5, lo / 1e5
            la, lo = round(la, 5), round(lo, 5)
        except (TypeError, ValueError): la = lo = None
        if la is not None and not (-60 < la < 60 and -180 < lo < 180): la = lo = None
        sts.append({"id": p.get("id"), "a": re.sub(r"\s+", " ", (p.findtext("adresse") or "")).strip(), "cp": cp, "city": v, "d": d, "la": la, "lo": lo, "p": prices})
    return filter_outliers(sts)


LO, HI = 0.85, 1.35


def filter_outliers(sts):
    """Drop prices < 0.85x or > 1.35x the national median of that fuel."""
    dropped, bounds = {}, {}
    for fu in FUELS:
        v = [s["p"][fu][0] for s in sts if fu in s["p"]]
        if v: m = statistics.median(v); bounds[fu] = (LO * m, HI * m)
    for s in sts:
        for fu in list(s["p"]):
            lo, hi = bounds[fu]
            if not (lo <= s["p"][fu][0] <= hi):
                del s["p"][fu]; dropped[fu] = dropped.get(fu, 0) + 1
    return [s for s in sts if s["p"]], dropped


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    try:
        sts, dropped = parse(get(), today)
    except Exception as ex:  # noqa: BLE001
        print("fuel_fr: fetch/parse failed:", ex); sys.exit(1)
    if len(sts) < MINST:
        print("fuel_fr: only", len(sts), "stations, keeping old file"); sys.exit(1)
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
        ss = sorted(ss, key=lambda s: (s["cp"], s["a"], s["id"]))
        cities[f"{cs}-{d.lower()}"] = {"name": name, "dept": d, "cp": sorted({s["cp"] for s in ss}), "f": f,
                                       "st": [{k: v for k, v in (("id", s["id"]), ("a", s["a"]), ("cp", s["cp"]), ("la", s["la"]), ("lo", s["lo"]), ("p", s["p"])) if v is not None} for s in ss]}
    def aggs(sub):
        return {fu: agg([s["p"][fu][0] for s in sub if fu in s["p"]]) for fu in FUELS if any(fu in s["p"] for s in sub)}
    depts = {}
    for d in sorted({s["d"] for s in sts}):
        sub = [s for s in sts if s["d"] == d]
        depts[d] = {"stations": len(sub), "cities": sum(1 for c in cities.values() if c["dept"] == d), "f": aggs(sub)}
    out = {"generated": today.isoformat(), "source": "Ministère de l'Économie – prix-carburants.gouv.fr / data.economie.gouv.fr (instantaneous fuel prices, reported by stations)",
           "source_url": "https://www.prix-carburants.gouv.fr/", "data_url": URL, "licence": "Licence Ouverte v2.0 (Etalab)",
           "licence_url": "https://www.etalab.gouv.fr/licence-ouverte-open-licence/", "unit": "EUR per litre", "max_age_days": MAXAGE,
           "outliers_dropped": dropped, "stations": len(sts), "national": aggs(sts), "depts": depts, "cities": dict(sorted(cities.items()))}
    tmp = OUTF + ".tmp"
    json.dump(out, open(tmp, "w"), separators=(",", ":"), ensure_ascii=False)
    os.replace(tmp, OUTF)
    print("fuel_fr:", len(sts), "stations,", len(cities), "cities,", len(depts), "depts,", os.path.getsize(OUTF), "bytes")


main()
