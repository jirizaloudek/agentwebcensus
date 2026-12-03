#!/usr/bin/env python3
"""Availability check of package-only MCP servers (registry servers without a remote endpoint) against their
package registry: npm (registry.npmjs.org + api.npmjs.org weekly downloads) and PyPI (pypi.org JSON API).
One metadata request per package (+1 download count for npm). Never installs or runs anything.

Usage: check_packages.py [--servers data/mcp/servers.json] [--out data/health/packages.json] [--daily] [--max N]
--daily: packages not yet in --out + the 1/7 whose crc32 % 7 == today's ordinal % 7 (each package re-checked weekly).
--max: cap on packages checked per run (new ones first); the rest wait for the next run.
Output: merged list of records (latest check per package, plus prev_* fields of the check before)."""
import argparse, datetime, json, os, re, sys, threading, time, urllib.parse, urllib.request, urllib.error, zlib
from concurrent.futures import ThreadPoolExecutor

UA = "AgentWebCensusBot/0.1 (+https://agents.datacensus.org/about/; MCP package availability check, each package at most once a week)"
TIMEOUT, CONC, CAP = 15, 32, 8 * 1024 * 1024
TODAY = datetime.date.today().isoformat()


def get(url, accept="application/json"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return r.status, json.loads(r.read(CAP))
        except urllib.error.HTTPError as ex:
            if ex.code == 429 or ex.code >= 500:
                time.sleep(2 + 3 * attempt); continue
            return ex.code, None
        except Exception:
            time.sleep(1 + attempt)
    return None, None


def d10(s): return (s or "")[:10] or None


def check_npm(pkg):
    st, d = get("https://registry.npmjs.org/" + urllib.parse.quote(pkg, safe="@"))
    r = {"exists": st == 200 and isinstance(d, dict) and bool(d.get("versions")), "http_status": st}
    if st is None: r["error"] = "request failed"
    if not r["exists"]:
        if isinstance(d, dict) and d.get("time", {}).get("unpublished"): r["unpublished"] = True
        return r
    latest = (d.get("dist-tags") or {}).get("latest")
    t = d.get("time") or {}
    v = (d.get("versions") or {}).get(latest) or {}
    r.update({"latest_version": latest, "latest_published": d10(t.get(latest)), "created": d10(t.get("created")),
              "versions_count": len(d.get("versions") or {}), "license": (v.get("license") if isinstance(v.get("license"), str) else None),
              "deprecated": bool(v.get("deprecated")), "node_engine": ((v.get("engines") or {}).get("node") if isinstance(v.get("engines"), dict) else None),
              "has_bin": bool(v.get("bin"))})
    st2, dl = get("https://api.npmjs.org/downloads/point/last-week/" + urllib.parse.quote(pkg, safe="@"))
    if st2 == 200 and isinstance(dl, dict) and "downloads" in dl:
        r["weekly_downloads"] = dl["downloads"]
    return r


def check_pypi(pkg):
    st, d = get("https://pypi.org/pypi/" + urllib.parse.quote(pkg) + "/json")
    r = {"exists": st == 200 and isinstance(d, dict), "http_status": st}
    if st is None: r["error"] = "request failed"
    if not r["exists"]: return r
    info = d.get("info") or {}
    rel = d.get("releases") or {}
    files = rel.get(info.get("version")) or d.get("urls") or []
    up = sorted(f.get("upload_time_iso_8601") or f.get("upload_time") or "" for f in files)
    first = sorted((f.get("upload_time") or "") for fs in rel.values() for f in fs if f.get("upload_time"))
    lic = info.get("license_expression") or info.get("license")
    r.update({"latest_version": info.get("version"), "latest_published": d10(up[0] if up else None), "created": d10(first[0] if first else None),
              "versions_count": len([k for k, v in rel.items() if v]), "license": (lic[:60] if isinstance(lic, str) and lic.strip() else None),
              "deprecated": bool(files) and all(f.get("yanked") for f in files), "requires_python": info.get("requires_python")})
    return r


CHECK = {"npm": check_npm, "pypi": check_pypi}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--servers", default="data/mcp/servers.json"); ap.add_argument("--out", default="data/health/packages.json")
    ap.add_argument("--daily", action="store_true"); ap.add_argument("--max", type=int, default=0); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--budget", type=int, default=0, help="stop starting new checks after this many seconds (unchecked ones wait for the next run)")
    a = ap.parse_args()
    S = json.load(open(a.servers))
    jobs, seen = [], set()
    for s in S:
        if s.get("remote_urls") or s.get("status") == "deleted": continue
        for pid in s.get("package_ids") or []:
            reg, _, pkg = pid.partition(":")
            if reg in CHECK and pkg and re.fullmatch(r"[@A-Za-z0-9._/~-]{1,214}", pkg):
                if s["name"] not in seen: jobs.append({"name": s["name"], "registry": reg, "package": pkg})
                seen.add(s["name"]); break
    prev = {}
    if os.path.exists(a.out):
        for r in json.load(open(a.out)): prev[r["name"]] = r
    names = {j["name"] for j in jobs}
    slot = datetime.date.today().toordinal() % 7
    new = [j for j in jobs if j["name"] not in prev or prev[j["name"]].get("package") != j["package"]]
    newn = {j["name"] for j in new}
    stale = (datetime.date.today() - datetime.timedelta(days=7)).isoformat()
    due = [j for j in jobs if j["name"] not in newn and prev[j["name"]].get("checked") != TODAY and (not a.daily or zlib.crc32(j["package"].encode()) % 7 == slot
                                                        or (prev[j["name"]].get("checked") or "") < stale)]
    due.sort(key=lambda j: prev[j["name"]].get("checked") or "")  # oldest check first
    todo = new + due
    if a.max: todo = todo[:a.max]
    if a.limit: todo = todo[:a.limit]
    print(f"{len(jobs)} package-only servers (npm/pypi); {len(new)} new, {len(due)} due; checking {len(todo)}", file=sys.stderr)
    lock, n, t0 = threading.Lock(), [0], time.time()

    def work(j):
        if a.budget and time.time() - t0 > a.budget: return None
        try: r = CHECK[j["registry"]](j["package"])
        except Exception as ex: r = {"exists": None, "error": f"internal: {ex}"[:100]}
        with lock:
            n[0] += 1
            if n[0] % 500 == 0 or r.get("http_status") == 429: print(f"{n[0]}/{len(todo)} {time.time()-t0:.0f}s", file=sys.stderr)
        return {**j, **r, "checked": TODAY}

    with ThreadPoolExecutor(CONC) as ex:
        results = list(ex.map(work, todo))
    skipped = sum(1 for r in results if r is None)
    results = [r for r in results if r is not None]
    if skipped: print(f"budget reached: {skipped} checks left for the next run", file=sys.stderr)
    for r in results:
        if r.get("exists") is None and r["name"] in prev: continue  # network failure: keep last good record
        p = prev.get(r["name"])
        if p and p.get("checked") != TODAY and p.get("package") == r["package"]:
            r["prev_checked"], r["prev_exists"], r["prev_version"] = p.get("checked"), p.get("exists"), p.get("latest_version")
        elif p and p.get("checked") == TODAY:
            for k in ("prev_checked", "prev_exists", "prev_version"):
                if k in p: r[k] = p[k]
        prev[r["name"]] = r
    out = sorted((r for k, r in prev.items() if k in names), key=lambda r: r["name"])
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(out, open(a.out + ".tmp", "w"), separators=(",", ":")); os.replace(a.out + ".tmp", a.out)
    ok = sum(1 for r in out if r.get("exists"))
    print(f"done {len(results)} in {time.time()-t0:.0f}s; {len(out)} records, {ok} available", file=sys.stderr)


if __name__ == "__main__":
    main()
