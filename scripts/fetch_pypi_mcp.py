#!/usr/bin/env python3
"""MCP-related PyPI packages that are not in the official MCP Registry. Candidate names come from the PyPI simple index
(name match on "mcp" / "mcp-server" / "modelcontextprotocol"), metadata from the per-project JSON API (pypi.org/pypi/<name>/json).
Nothing is installed or run. Incremental: new candidates + a rolling 1/7 (crc32(name) % 7 == today ordinal % 7), oldest first.
Usage: fetch_pypi_mcp.py [--out data/health/pypi_mcp.json] [--servers data/mcp/servers.json] [--packages data/health/packages.json]
       [--simple-file local_simple.json] [--budget SECONDS] [--max N]"""
import argparse, datetime, json, os, re, sys, threading, time, urllib.parse, urllib.request, urllib.error, zlib
from concurrent.futures import ThreadPoolExecutor

UA = "AgentWebCensusBot/0.1 (+https://agents.datacensus.org/about/)"
TIMEOUT, CONC, CAP, MIN_OUT = 15, 16, 16 * 1024 * 1024, 2000
NAME_RE = re.compile(r"(^|[-_.])mcp([-_.]|$)|mcp-?server|modelcontextprotocol", re.I)
TODAY = datetime.date.today()
TODAY_S = TODAY.isoformat()


def norm(n): return re.sub(r"[-_.]+", "-", n).lower()


def get(url, accept="application/json", cap=CAP, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read(cap)
        except urllib.error.HTTPError as ex:
            if ex.code == 429 or ex.code >= 500:
                time.sleep(2 + 3 * attempt); continue
            return ex.code, None
        except Exception:
            time.sleep(1 + attempt)
    return None, None


def d10(s): return (s or "")[:10] or None


def check(name):
    """-> ('keep', rec) | ('reject', None) | ('gone', None) | ('error', None)"""
    st, raw = get("https://pypi.org/pypi/" + urllib.parse.quote(name) + "/json")
    if st == 404: return "gone", None
    if st != 200 or raw is None: return "error", None
    try: d = json.loads(raw)
    except Exception: return "error", None
    info = d.get("info") or {}
    summary = (info.get("summary") or "").strip()
    rel = {k: v for k, v in (d.get("releases") or {}).items() if v}
    files = (d.get("releases") or {}).get(info.get("version")) or d.get("urls") or []
    if not summary or (files and all(f.get("yanked") for f in files)): return "reject", None
    up = sorted(f.get("upload_time_iso_8601") or f.get("upload_time") or "" for f in files)
    latest = d10(up[0] if up else None)
    first = sorted(f.get("upload_time") or "" for fs in rel.values() for f in fs if f.get("upload_time"))
    created = d10(first[0] if first else None)
    recent = False
    if latest:
        try: recent = (TODAY - datetime.date.fromisoformat(latest)).days <= 180
        except ValueError: pass
    if not (len(rel) >= 2 or recent): return "reject", None
    lic = info.get("license_expression") or info.get("license")
    urls = {}
    for k, u in (info.get("project_urls") or {}).items():
        kl = k.lower()
        key = "homepage" if kl in ("homepage", "home", "home-page", "website") else "repository" if kl in ("repository", "repo", "github", "code") else "source" if kl in ("source", "source code", "sourcecode") else None
        if key and key not in urls and isinstance(u, str) and u.startswith(("https://", "http://")): urls[key] = u[:200]
    if info.get("home_page") and "homepage" not in urls and str(info["home_page"]).startswith(("https://", "http://")): urls["homepage"] = info["home_page"][:200]
    return "keep", {"name": info.get("name") or name, "version": info.get("version"), "summary": summary[:200], "latest_published": latest,
                    "created": created, "releases": len(rel), "requires_python": info.get("requires_python"),
                    "license": (lic[:60] if isinstance(lic, str) and lic.strip() and len(lic) < 400 else None), "project_urls": urls, "checked": TODAY_S}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/health/pypi_mcp.json")
    ap.add_argument("--servers", default="data/mcp/servers.json")
    ap.add_argument("--packages", default="data/health/packages.json")
    ap.add_argument("--simple-file")
    ap.add_argument("--budget", type=int, default=0)
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    if a.simple_file: simple = json.load(open(a.simple_file))
    else:
        st, raw = get("https://pypi.org/simple/", "application/vnd.pypi.simple.v1+json", cap=200 * 1024 * 1024, timeout=180)
        if st != 200: print("simple index failed", st, file=sys.stderr); sys.exit(1)
        simple = json.loads(raw)
    names = [p["name"] for p in simple["projects"]]
    cands = {norm(n): n for n in names if NAME_RE.search(n)}
    reg = set()
    if os.path.exists(a.servers):
        for s in json.load(open(a.servers)):
            for pid in s.get("package_ids") or []:
                if pid.startswith("pypi:"): reg.add(norm(pid[5:].split("==")[0].split("@")[0]))
    if os.path.exists(a.packages):
        reg |= {norm(p["package"]) for p in json.load(open(a.packages)) if p.get("registry") == "pypi"}
    n_cand = len(cands); n_reg = len([k for k in cands if k in reg])
    cands = {k: v for k, v in cands.items() if k not in reg}
    prev, rej = {}, {}
    if os.path.exists(a.out):
        o = json.load(open(a.out))
        prev = {norm(p["name"]): p for p in o.get("packages", [])}
        rej = o.get("rejected") or {}
    prev = {k: v for k, v in prev.items() if k in cands}; rej = {k: v for k, v in rej.items() if k in cands}
    slot = TODAY.toordinal() % 7
    def last(k): return (prev.get(k) or {}).get("checked") or rej.get(k) or ""
    due = [k for k in cands if k not in prev and k not in rej]
    due += [k for k in cands if (k in prev or k in rej) and last(k) != TODAY_S and zlib.crc32(cands[k].encode()) % 7 == slot]
    due.sort(key=last)
    if a.max: due = due[:a.max]
    print(f"candidates {n_cand}, in registry {n_reg}, to check {len(due)}", file=sys.stderr)
    t0 = time.time(); lock = threading.Lock(); stats = {"keep": 0, "reject": 0, "gone": 0, "error": 0, "skipped": 0}; done = [0]

    def job(k):
        if a.budget and time.time() - t0 > a.budget: stats["skipped"] += 1; return
        res, rec = check(cands[k])
        with lock:
            stats[res] += 1
            if res == "keep": prev[k] = rec; rej.pop(k, None)
            elif res == "reject": prev.pop(k, None); rej[k] = TODAY_S
            elif res == "gone": prev.pop(k, None); rej.pop(k, None)
            done[0] += 1
            if done[0] % 500 == 0: print(done[0], stats, f"{time.time()-t0:.0f}s", file=sys.stderr, flush=True)
    with ThreadPoolExecutor(CONC) as ex: list(ex.map(job, due))
    out = sorted(prev.values(), key=lambda r: r["name"].lower())
    res = {"fetched": TODAY_S, "candidates": n_cand, "excluded_in_registry": n_reg, "count": len(out), "rejected_count": len(rej),
           "run": stats, "packages": out, "rejected": rej}
    if len(out) < MIN_OUT:
        print(f"only {len(out)} packages (< {MIN_OUT}); refusing to overwrite {a.out}", file=sys.stderr); sys.exit(1)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f: json.dump(res, f, ensure_ascii=False, separators=(",", ":"))
    print(json.dumps({k: v for k, v in res.items() if k not in ("packages", "rejected")}))


if __name__ == "__main__":
    main()
