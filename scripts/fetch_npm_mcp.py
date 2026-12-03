#!/usr/bin/env python3
"""MCP servers published on npm that are not in the official MCP Registry, via the npm search API
(registry.npmjs.org/-/v1/search). Metadata only, taken from the search objects; nothing is installed or run.
Usage: fetch_npm_mcp.py [--out data/health/npm_mcp.json] [--servers data/mcp/servers.json] [--packages data/health/packages.json]"""
import argparse, datetime, json, os, re, sys, time, urllib.parse, urllib.request, urllib.error

UA = "AgentWebCensusBot/0.1 (+https://agents.datacensus.org/about/)"
QUERIES = ["keywords:mcp-server", "keywords:model-context-protocol", "keywords:modelcontextprotocol", "keywords:mcp-tool",
           "keywords:mcp-tools", "keywords:mcp", "mcp server", "mcp-server"]
MAX_REQ, DELAY, SIZE, CAP, MIN_OUT = 150, 0.5, 250, 20000, 2000
MCP_RE = re.compile(r"\bmcp\b|model context protocol|modelcontextprotocol", re.I)
SERVER_RE = re.compile(r"server", re.I)
reqs = 0


def search(q, frm):
    global reqs
    url = "https://registry.npmjs.org/-/v1/search?" + urllib.parse.urlencode({"text": q, "size": SIZE, "from": frm})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    for attempt in range(3):
        if reqs >= MAX_REQ: return None
        reqs += 1; time.sleep(DELAY)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read(16 * 1024 * 1024))
        except urllib.error.HTTPError as ex:
            if ex.code == 400: return None
            time.sleep(3 * (attempt + 1))
        except Exception:
            time.sleep(2 * (attempt + 1))
    return None


def keep(pk):
    kw = [k for k in (pk.get("keywords") or []) if isinstance(k, str)]
    hay = " ".join([pk.get("name", ""), " ".join(kw), pk.get("description") or ""])
    if not MCP_RE.search(hay): return False
    return bool(SERVER_RE.search(hay)) or "mcp-server" in [k.lower() for k in kw]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/health/npm_mcp.json")
    ap.add_argument("--servers", default="data/mcp/servers.json")
    ap.add_argument("--packages", default="data/health/packages.json")
    a = ap.parse_args()
    today = datetime.date.today().isoformat()
    found, per_query = {}, {}
    for q in QUERIES:
        n_new = n_seen = 0; prev_first = None; frm = 0
        while reqs < MAX_REQ:
            d = search(q, frm)
            objs = (d or {}).get("objects") or []
            if not objs: break
            first = objs[0].get("package", {}).get("name")
            if first == prev_first or (frm > 0 and first == per_query.get("_first0")): break
            if frm == 0: per_query["_first0"] = first
            prev_first = first
            for o in objs:
                pk = o.get("package") or {}
                nm = pk.get("name")
                if not nm: continue
                n_seen += 1
                if nm not in found:
                    n_new += 1
                    found[nm] = o
            if len(objs) < SIZE: break
            frm += SIZE
        per_query.pop("_first0", None)
        per_query[q] = {"seen": n_seen, "new": n_new}
        print(q, per_query[q], "requests", reqs, file=sys.stderr)
    reg = set()
    if os.path.exists(a.servers):
        for s in json.load(open(a.servers)):
            for pid in s.get("package_ids") or []:
                if pid.startswith("npm:"): reg.add(pid[4:].rsplit("@", 1)[0] if re.match(r"npm:[^@]+@", pid) or pid.count("@") > 1 else pid[4:])
    if os.path.exists(a.packages):
        reg |= {p["package"] for p in json.load(open(a.packages)) if p.get("registry") == "npm"}
    out, excl_filter, excl_reg = [], 0, 0
    for nm, o in found.items():
        pk = o["package"]
        if not keep(pk): excl_filter += 1; continue
        if nm in reg: excl_reg += 1; continue
        dl = o.get("downloads") or {}; lk = pk.get("links") or {}
        out.append({"name": nm, "version": pk.get("version"), "description": (pk.get("description") or "")[:500],
                    "keywords": [k for k in (pk.get("keywords") or []) if isinstance(k, str)][:12], "date": (pk.get("date") or "")[:10],
                    "npm": lk.get("npm"), "homepage": lk.get("homepage"), "repository": lk.get("repository"),
                    "publisher": (pk.get("publisher") or {}).get("username"),
                    "weekly": dl.get("weekly"), "monthly": dl.get("monthly"), "dependents": o.get("dependents")})
    out.sort(key=lambda r: (-(r["weekly"] or 0), r["name"]))
    out = out[:CAP]
    res = {"fetched": today, "queries": QUERIES, "per_query": per_query, "requests": reqs, "total_found": len(found),
           "excluded_not_server_like": excl_filter, "excluded_in_registry": excl_reg, "count": len(out), "packages": out}
    if len(out) < MIN_OUT:
        print(f"only {len(out)} packages (< {MIN_OUT}); refusing to overwrite {a.out}", file=sys.stderr); sys.exit(1)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f: json.dump(res, f, ensure_ascii=False, separators=(",", ":"))
    print(json.dumps({k: v for k, v in res.items() if k != "packages"}))


if __name__ == "__main__":
    main()
