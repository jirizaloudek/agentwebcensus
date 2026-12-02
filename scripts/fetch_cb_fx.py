#!/usr/bin/env python3
"""Official daily exchange rates from other central banks (CNB, NBP, Bank of Canada, Norges Bank, CBRT), last ~60 business days.
Output data/stats/cb_fx.json {generated, banks:{slug:{name,code,home,source,source_url,licence,dates,rates:{CCY:{date:rate per 1 unit}},amounts:{CCY:published unit}}}}.
Each bank in try/except; keeps the old file if < 3 banks succeed; never fails the workflow."""
import json, re, sys, os, urllib.request, datetime as dt
UA = {"User-Agent": "agentwebcensus/1.0 (+https://agents.datacensus.org)"}
OUTF = "data/stats/cb_fx.json"
KEEP = 60


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8")


def cnb():
    yrs = [dt.date.today().year] + ([dt.date.today().year - 1] if dt.date.today().month <= 3 else [])
    rates, amounts = {}, {}
    for y in yrs:
        for r in json.loads(get(f"https://api.cnb.cz/cnbapi/exrates/daily-year?year={y}&lang=EN"))["rates"]:
            c, a = r["currencyCode"], r["amount"]
            rates.setdefault(c, {})[r["validFor"]] = r["rate"] / a
            amounts[c] = a
    return rates, amounts


def nbp():
    rates = {}
    for t in json.loads(get("https://api.nbp.pl/api/exchangerates/tables/A/last/60/?format=json")):
        for r in t["rates"]:
            rates.setdefault(r["code"], {})[t["effectiveDate"]] = r["mid"]
    return rates, {}


def boc():
    start = (dt.date.today() - dt.timedelta(days=100)).isoformat()
    d = json.loads(get(f"https://www.bankofcanada.ca/valet/observations/group/FX_RATES_DAILY/json?start_date={start}"))
    rates = {}
    for o in d["observations"]:
        for k, v in o.items():
            m = re.fullmatch(r"FX([A-Z]{3})CAD", k)
            if m and v.get("v"):
                rates.setdefault(m[1], {})[o["d"]] = float(v["v"])
    return rates, {}


def norges():
    d = json.loads(get("https://data.norges-bank.no/api/data/EXR/B..NOK.SP?format=sdmx-json&lastNObservations=70"))["data"]
    st = d["structure"]
    base = [v["id"] for v in next(x for x in st["dimensions"]["series"] if x["id"] == "BASE_CUR")["values"]]
    times = [v["id"] for v in st["dimensions"]["observation"][0]["values"]]
    um_i = [a["id"] for a in st["attributes"]["series"]].index("UNIT_MULT")
    um_v = [int(v["id"]) for v in st["attributes"]["series"][um_i]["values"]]
    rates, amounts = {}, {}
    for key, s in d["dataSets"][0]["series"].items():
        c = base[int(key.split(":")[1])]
        mult = 10 ** um_v[s["attributes"][um_i]]
        for i, o in s["observations"].items():
            rates.setdefault(c, {})[times[int(i)]] = float(o[0]) / mult
        amounts[c] = mult
    return rates, amounts


def tcmb():
    x = get("https://www.tcmb.gov.tr/kurlar/today.xml")
    m = re.search(r'Date="(\d\d)/(\d\d)/(\d{4})"', x)
    day = f"{m[3]}-{m[1]}-{m[2]}"
    rates, amounts = {}, {}
    for c, body in re.findall(r'<Currency [^>]*?Kod="(\w+)"[^>]*>(.*?)</Currency>', x, re.S):
        u = re.search(r"<Unit>(\d+)</Unit>", body); b = re.search(r"<ForexBuying>([\d.]+)</ForexBuying>", body)
        if u and b:
            rates[c] = {day: float(b[1]) / int(u[1])}
            amounts[c] = int(u[1])
    return rates, amounts


BANKS = [
    ("czech-national-bank", "Czech National Bank", "CNB", "CZK", cnb, "https://www.cnb.cz/en/financial-markets/foreign-exchange-market/central-bank-exchange-rate-fixing/central-bank-exchange-rate-fixing/",
     "CNB foreign exchange fixing, published every working day around 14:30 CET; Zdroj: ČNB (Source: Czech National Bank). Per CNB website terms, information may be stored, passed on and reproduced if CNB is cited as the source and the content is not altered; rates quoted per 100 units by CNB are shown here per 1 unit for comparison (the CNB-published quote is given on each page)."),
    ("national-bank-of-poland", "National Bank of Poland", "NBP", "PLN", nbp, "https://nbp.pl/en/statistic-and-financial-reporting/rates/table-a/",
     "NBP average exchange rates, table A (mid rates); Source: Narodowy Bank Polski (NBP), official published mid rates; attribution given."),
    ("bank-of-canada", "Bank of Canada", "BoC", "CAD", boc, "https://www.bankofcanada.ca/rates/exchange/daily-exchange-rates/",
     "Bank of Canada daily average exchange rates (indicative); BoC terms allow free use, copying and distribution with attribution and an indication of changes."),
    ("norges-bank", "Norges Bank", "Norges Bank", "NOK", norges, "https://www.norges-bank.no/en/topics/Statistics/exchange_rates/",
     "Norges Bank exchange rates (spot, daily, ~16:00 CET); licence CC BY 4.0."),
    ("central-bank-of-turkey", "Central Bank of the Republic of Turkey", "CBRT", "TRY", tcmb, "https://www.tcmb.gov.tr/wps/wcm/connect/EN/TCMB+EN/Main+Menu/Statistics/Exchange+Rates/Indicative+Exchange+Rates",
     "CBRT indicative exchange rates (forex buying rate); Source: Central Bank of the Republic of Türkiye (CBRT), quoted with reference per CBRT disclaimer (non-commercial use; this site has no ads or paid services). Daily history accumulated by this site."),
]


def trim(rates):
    dates = sorted({d for s in rates.values() for d in s})[-KEEP:]
    ds = set(dates)
    cut = (dt.date.fromisoformat(dates[-1]) - dt.timedelta(days=7)).isoformat()  # drop discontinued currencies and index series
    return dates, {c: {d: round(v, 8) for d, v in sorted(s.items()) if d in ds} for c, s in rates.items() if max(s) >= cut and c not in ("TWI", "I44")}


try:
    old = json.load(open(OUTF)) if os.path.exists(OUTF) else {}
except Exception:  # noqa: BLE001
    old = {}
out, ok = {}, 0
for slug, name, short, home, fn, url, lic in BANKS:
    try:
        rates, amounts = fn()
        if slug in old.get("banks", {}) and slug == "central-bank-of-turkey":  # today-only source: accumulate history
            for c, s in old["banks"][slug]["rates"].items():
                for d, v in s.items(): rates.setdefault(c, {}).setdefault(d, v)
            amounts = {**old["banks"][slug].get("amounts", {}), **amounts}
        dates, rates = trim(rates)
        rates = {c: s for c, s in rates.items() if s and c != home}
        if not rates: raise ValueError("no data")
        ok += 1
        out[slug] = {"name": name, "short": short, "home": home, "source": name + " official exchange rates", "source_url": url, "licence": lic,
                     "dates": dates, "rates": rates, "amounts": {c: a for c, a in amounts.items() if c in rates and a != 1}}
        print(f"cb_fx {slug}: {len(rates)} currencies, {len(dates)} days, latest {dates[-1]}")
    except Exception as ex:  # noqa: BLE001
        print(f"cb_fx {slug} failed:", ex)
        if slug in old.get("banks", {}): out[slug] = old["banks"][slug]
if ok < 3:
    print("cb_fx: too few banks, keeping old file"); sys.exit(0)
json.dump({"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "banks": out}, open(OUTF, "w"), separators=(",", ":"))
