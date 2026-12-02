#!/usr/bin/env python3
"""US vehicle safety recalls (NHTSA, public domain; keyless API api.nhtsa.gov) by make/model/model year.
Output data/stats/recalls.json {generated, lists:{make|year: date}, camp:{campaign: {d,c,s,q,m,p,o,a}}, combos:{make|model|year: {c: checked, r:[campaign numbers]}}}.
Politeness: sequential, 0.2 s sleep, <= MAXREQ recall requests per run, oldest-checked first (new combos first). Stdlib only.
Never fails the workflow; stops after repeated API errors and keeps old data."""
import json, os, sys, time, urllib.error, urllib.request, urllib.parse, datetime as dt
UA = {"User-Agent": "agentwebcensus/1.0 (+https://agents.datacensus.org)"}
OUTF = "data/stats/recalls.json"
MAKES = ["Toyota", "Ford", "Chevrolet", "Honda", "Nissan", "Jeep", "Hyundai", "Kia", "Subaru", "Ram", "GMC", "Tesla", "BMW", "Mercedes-Benz", "Volkswagen", "Mazda",
         "Lexus", "Dodge", "Audi", "Buick", "Cadillac", "Chrysler", "Acura", "Volvo", "Infiniti", "Lincoln", "Mitsubishi", "Porsche", "Land Rover", "Genesis", "Mini",
         "Rivian", "Polestar", "Lucid", "Fiat"]
Y0, Y1 = 2016, 2027
MAXREQ = int(os.environ.get("RECALLS_MAXREQ", "3000"))
MAXLIST = int(os.environ.get("RECALLS_MAXLIST", "120"))          # model-list requests per run (re-list a make/year when older than LIST_DAYS)
LIST_DAYS = 14
BUDGET = int(os.environ.get("RECALLS_BUDGET", str(50 * 60)))  # seconds
T0 = time.time()
today = dt.date.today().isoformat()
errs = 0


class Stop(Exception): pass


def get(url):
    global errs
    last = None
    for i in range(3):
        try:
            b = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40))
            errs = 0
            time.sleep(0.2)
            return b
        except urllib.error.HTTPError as ex:
            try:  # NHTSA answers some valid "no recalls" queries with HTTP 400 plus a normal JSON body
                b = json.loads(ex.read())
                if isinstance(b.get("results"), list):
                    errs = 0
                    time.sleep(0.2)
                    return b
            except Exception:  # noqa: BLE001
                pass
            last = ex
            time.sleep(2 * (i + 1))
        except Exception as ex:  # noqa: BLE001
            last = ex
            time.sleep(2 * (i + 1))
    errs += 1
    if errs >= 5: raise Stop(f"API failing repeatedly: {last}")
    return None


def iso(d):
    try: return dt.datetime.strptime(d, "%d/%m/%Y").date().isoformat()
    except Exception: return d or ""  # noqa: BLE001


def cut(s, n):
    s = " ".join((s or "").split())
    return s if len(s) <= n else s[:n - 1].rsplit(" ", 1)[0] + "…"


def compact(x):
    r = {"d": iso(x.get("ReportReceivedDate")), "c": x.get("Component") or "",
         "s": cut(x.get("Summary"), 400), "q": cut(x.get("Consequence"), 250), "m": cut(x.get("Remedy"), 300)}
    if x.get("parkIt"): r["p"] = 1
    if x.get("parkOutSide"): r["o"] = 1
    if x.get("overTheAirUpdate"): r["a"] = 1
    return r


try:
    old = json.load(open(OUTF)) if os.path.exists(OUTF) else {}
except Exception:  # noqa: BLE001
    old = {}
lists, combos, camp = old.get("lists", {}), old.get("combos", {}), old.get("camp", {})
try:
    # 1) refresh model lists (oldest first)
    pairs = sorted(((lists.get(f"{m}|{y}", ""), m, y) for m in MAKES for y in range(Y0, Y1 + 1)))
    nl = 0
    for last, m, y in pairs:
        if nl >= MAXLIST or (last and last > (dt.date.today() - dt.timedelta(days=LIST_DAYS)).isoformat()): break
        r = get(f"https://api.nhtsa.gov/products/vehicle/models?modelYear={y}&make={urllib.parse.quote(m)}&issueType=r")
        nl += 1
        if r is None: continue
        lists[f"{m}|{y}"] = today
        for x in r.get("results", []):
            if (x.get("make") or "").upper() != m.upper(): continue
            k = f"{m}|{x['model']}|{y}"
            combos.setdefault(k, {"c": "", "r": []})
    print(f"recalls: {nl} model-list requests, {len(combos)} combos")
    # 2) recalls per combo, never-checked first (newer years first), then oldest
    todo = sorted(combos, key=lambda k: (combos[k]["c"], -int(k.rsplit("|", 1)[1]), k))
    n = 0
    for k in todo:
        if n >= MAXREQ or time.time() - T0 > BUDGET: break
        m, mod, y = k.split("|")
        r = get(f"https://api.nhtsa.gov/recalls/recallsByVehicle?make={urllib.parse.quote(m)}&model={urllib.parse.quote(mod)}&modelYear={y}")
        n += 1
        if r is None or "results" not in r: continue
        rec = []
        for x in r["results"]:
            cn = x.get("NHTSACampaignNumber")
            if not cn or cn in rec: continue
            rec.append(cn); camp[cn] = compact(x)
        rec.sort(key=lambda z: camp[z]["d"], reverse=True)
        combos[k] = {"c": today, "r": rec}
    print(f"recalls: {n} recall requests in {time.time() - T0:.0f}s; {sum(1 for v in combos.values() if v['c'])}/{len(combos)} combos checked")
except Stop as ex:
    print("recalls: stopped:", ex)
except Exception as ex:  # noqa: BLE001
    print("recalls failed:", ex)
if combos:
    used = {c for v in combos.values() for c in v["r"]}
    camp = {k: v for k, v in camp.items() if k in used}
    json.dump({"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "lists": lists, "camp": camp, "combos": combos}, open(OUTF, "w"), separators=(",", ":"))
sys.exit(0)
