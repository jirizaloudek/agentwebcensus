"""Small per-letter shards of city fuel prices (France, Italy) for the MCP worker (10 ms CPU budget per request):
site/data/fuel-city/<fr|it>/<first character of city key>.json -> {key: [name, region, {fuel: [min, median, n, cheapest address, date]}]}"""
import json, os
from sitelib import OUT


def build():
    n = 0
    for cc, f, reg in (("fr", "data/stats/fuel_fr.json", "dept"), ("it", "data/stats/fuel_it.json", "prov")):
        if not os.path.exists(f): continue
        D = json.load(open(f)); sh = {}
        for k, c in D["cities"].items():
            fu = {}
            for fuel, a in c["f"].items():
                best = min((s for s in c["st"] if fuel in s["p"]), key=lambda s: s["p"][fuel][0], default=None)
                fu[fuel] = [a["min"], a["med"], a["n"], best["a"] if best else "", best["p"][fuel][1] if best else ""]
            sh.setdefault(k[0], {})[k] = [c["name"], c[reg], fu]
        os.makedirs(f"{OUT}/data/fuel-city/{cc}", exist_ok=True)
        for ch, m in sh.items():
            json.dump({"generated": D["generated"], "cities": m}, open(f"{OUT}/data/fuel-city/{cc}/{ch}.json", "w"), separators=(",", ":"), ensure_ascii=False)
            n += 1
    return n
