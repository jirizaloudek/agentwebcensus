#!/usr/bin/env python3
"""Official retail fuel prices: EU Weekly Oil Bulletin (European Commission, DG ENER; prices with taxes, EUR/1000 L -> EUR/L) and US EIA weekly retail gasoline/diesel (USD/gal).
Output data/stats/fuel.json {generated, eu:{...,dates,countries:{ISO2:{fuel:{date:EUR/L}}}}, us:{...,dates,series:{gasoline:{date:USD/gal},diesel:{...}}}}.
Stdlib only (xlsx via zipfile+xml; EIA via its HTML history tables). Each source in try/except; keeps old data on failure; never fails the workflow."""
import json, re, sys, os, io, time, zipfile, urllib.request, datetime as dt
from xml.etree import ElementTree as ET
UA = {"User-Agent": "agentwebcensus/1.0 (+https://agents.datacensus.org)"}
OUTF = "data/stats/fuel.json"
KEEP = 13
WOB_PAGE = "https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en"
FUELS = {"euro95": "euro95", "diesel": "diesel", "heating_oil": "heating_oil", "LPG": "lpg"}
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def get(url, tries=4, check=None):
    last = None
    for i in range(tries):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
            if check is None or check(b): return b
            last = ValueError("unexpected content")
        except Exception as ex:  # noqa: BLE001
            last = ex
        time.sleep(3 * (i + 1))
    raise last


def col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref)[0]: n = n * 26 + ord(ch) - 64
    return n - 1


def xlsx_sheet(b, wanted):
    z = zipfile.ZipFile(io.BytesIO(b))
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            ss.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
    names = [s.get("name") for s in ET.fromstring(z.read("xl/workbook.xml")).find("m:sheets", NS)]
    i = names.index(wanted) + 1
    rows = []
    for r in ET.fromstring(z.read(f"xl/worksheets/sheet{i}.xml")).iter("{%s}row" % NS["m"]):
        d = {}
        for c in r.findall("m:c", NS):
            v = c.find("m:v", NS); t = c.get("t")
            if t == "inlineStr": d[col(c.get("r"))] = "".join(x.text or "" for x in c.iter("{%s}t" % NS["m"]))
            elif v is not None: d[col(c.get("r"))] = ss[int(v.text)] if t == "s" else v.text
        rows.append(d)
    return rows


def eu():
    page = get(WOB_PAGE, check=lambda b: b"download" in b).decode("utf-8", "replace")
    links = [m for m in re.findall(r'href="(/document/download/[^"]+)"', page) if re.search(r"History", m, re.I) and ".xlsx" in m.lower()]
    if not links: raise ValueError("history xlsx link not found")
    url = "https://energy.ec.europa.eu" + links[0].replace("&amp;", "&")
    b = get(url, check=lambda b: b[:2] == b"PK")
    rows = xlsx_sheet(b, "Prices with taxes")
    head = rows[0]
    cmap = {}  # column -> (code, fuel)
    for c, name in head.items():
        m = re.fullmatch(r"([A-Z]{2,3})_price_with_tax_(\w+)", name or "")
        if m and m[2] in FUELS: cmap[c] = (m[1], FUELS[m[2]])
    out = {}
    for r in rows[3:]:
        try: d = (dt.date(1899, 12, 30) + dt.timedelta(int(float(r[0])))).isoformat()
        except Exception: continue  # noqa: BLE001
        if len(out) and d not in out and len(out) >= KEEP: break
        for c, (code, f) in cmap.items():
            if c in r:
                try: v = float(r[c]) / 1000
                except ValueError: continue
                if v > 0: out.setdefault(d, {}).setdefault(code, {})[f] = round(v, 5)
    dates = sorted(out)[-KEEP:]
    countries = {}
    for d in dates:
        for code, fs in out[d].items():
            if code in ("EUR", "UK"): code = "EA" if code == "EUR" else code
            for f, v in fs.items(): countries.setdefault(code, {}).setdefault(f, {})[d] = v
    # EU history file is reused; "EU" = EU27 weighted average, "EA" = euro area weighted average
    if "EU" not in countries: raise ValueError("no EU average")
    return {"dates": dates, "countries": countries, "file_url": url}


def eia_series(sid):
    h = get(f"https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s={sid}&f=W", check=lambda b: b"Year-Month" in b).decode("utf-8", "replace")
    obs = {}
    for tr in re.findall(r"<tr>(.*?)</tr>", h, re.S):
        tds = [re.sub(r"&nbsp;|<[^>]+>|\s", "", x) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        m = re.fullmatch(r"(\d{4})-[A-Za-z]{3}", tds[0]) if tds else None
        if not m: continue
        for i in range(1, len(tds) - 1, 2):
            dm = re.fullmatch(r"(\d\d)/(\d\d)", tds[i])
            if dm and re.fullmatch(r"[\d.]+", tds[i + 1]):
                obs[f"{m[1]}-{dm[1]}-{dm[2]}"] = float(tds[i + 1])
    if not obs: raise ValueError("no EIA observations " + sid)
    return dict(sorted(obs.items())[-KEEP:])


def us():
    g = eia_series("EMM_EPMR_PTE_NUS_DPG"); d = eia_series("EMD_EPD2D_PTE_NUS_DPG")
    return {"dates": sorted(set(g) | set(d)), "series": {"gasoline": g, "diesel": d}}


try:
    old = json.load(open(OUTF)) if os.path.exists(OUTF) else {}
except Exception:  # noqa: BLE001
    old = {}
out = {"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
try:
    e_ = eu()
    prev = old.get("eu", {}).get("countries", {})
    for code, fs in prev.items():  # accumulate older weeks the new file no longer covers
        for f, s in fs.items():
            for d, v in s.items():
                if d not in e_["dates"] and d >= (dt.date.fromisoformat(e_["dates"][-1]) - dt.timedelta(weeks=KEEP + 13)).isoformat():
                    e_["countries"].setdefault(code, {}).setdefault(f, {}).setdefault(d, v)
    e_["dates"] = sorted({d for fs in e_["countries"].values() for s in fs.values() for d in s})[-(KEEP + 13):]
    out["eu"] = {"source": "European Commission, DG ENER, Weekly Oil Bulletin: consumer prices of petroleum products inclusive of duties and taxes",
                 "source_url": WOB_PAGE, "unit": "EUR per litre (published as EUR per 1000 L)",
                 "licence": "Commission Decision 2011/833/EU: content owned by the EU is licensed under CC BY 4.0; the bulletin states reproduction is authorised provided the source is acknowledged.",
                 **e_}
    print("fuel eu:", len(e_["countries"]), "codes,", e_["dates"][-1])
except Exception as ex:  # noqa: BLE001
    print("fuel eu failed:", ex)
    if "eu" in old: out["eu"] = old["eu"]
try:
    u = us()
    out["us"] = {"source": "U.S. Energy Information Administration (EIA), Gasoline and Diesel Fuel Update: weekly retail prices (regular gasoline all formulations; on-highway diesel)",
                 "source_url": "https://www.eia.gov/petroleum/gasdiesel/", "unit": "USD per US gallon (1 gal = 3.78541 L)",
                 "licence": "U.S. government publication, public domain (EIA copyrights and reuse policy); citing EIA as the source is requested.", **u}
    print("fuel us: latest", u["dates"][-1])
except Exception as ex:  # noqa: BLE001
    print("fuel us failed:", ex)
    if "us" in old: out["us"] = old["us"]
if "eu" not in out and "us" not in out:
    print("fuel: nothing fetched, keeping old file"); sys.exit(0)
json.dump(out, open(OUTF, "w"), separators=(",", ":"))
