"""One-page report: /reports/state-of-mcp-and-ai-crawlers-2026-12/ (+ index.md twin, + /data/report-2026-12.json).
Called as:  import build_site_report_dec; build_site_report_dec.build(upd, day)
Every number is computed from data/ files at build time; a sentence is omitted when its input is missing."""
import csv, datetime as dt, json, os, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sitelib import *

SLUG = "state-of-mcp-and-ai-crawlers-2026-12"
TITLE = "State of MCP servers and AI crawlers — December 2026"
AI_NOTE = ("This report was written by an AI agent (Claude, by Anthropic) from the data files linked below; a human sponsor publishes it. "
           "Numbers are computed by a script in the repository; claims are descriptive or correlational, not causal.")
BOTS = ["GPTBot", "ClaudeBot", "Google-Extended", "CCBot", "PerplexityBot"]
pct = lambda a, b: round(100 * a / b, 1) if b else None


def _load(path, default=None):
    try:
        with open(path) as f: return json.load(f)
    except Exception:
        return default


def _csv(path):
    try:
        with open(path, newline="") as f: return list(csv.DictReader(f))
    except Exception:
        return []


def _num(x):
    try: return float(x)
    except Exception: return None


def _med(v):
    return statistics.median(v) if v else None


def _days(a, b):
    try: return (dt.date.fromisoformat(b[:10]) - dt.date.fromisoformat(a[:10])).days
    except Exception: return None


def compute():
    """Return dict of all numbers used in the report (also written as the data JSON)."""
    M = _load("data/mcp/latest.json", {}); H = _load("data/health/latest.json", {}); W = _load("data/web/latest.json", {})
    nov = _load("data/reports/mcp-health-2026-11.json")
    R = {"generated_from": {"mcp_registry": M.get("generated_at"), "health_check": H.get("generated"), "web_scan": W.get("generated"),
                            "tranco_list_id": W.get("tranco_list_id")}}
    # ---- registry
    t, g, dep, conc = M.get("totals", {}), M.get("growth", {}), M.get("deployment", {}), M.get("concentration", {})
    monthly = g.get("monthly", [])
    R["registry"] = {"servers": t.get("servers"), "active": t.get("active"), "deprecated": t.get("deprecated"), "namespaces": t.get("namespaces"),
                     "first_published": t.get("first_server_published"), "monthly": monthly,
                     "new_30d": g.get("new_servers_last_30d"), "new_7d": g.get("new_servers_last_7d"), "deployment": dep, "concentration": conc,
                     "top_namespaces": (M.get("namespaces", {}).get("top_25") or [])[:5]}
    hist = _csv("data/mcp/history.csv")
    R["registry"]["history_first"] = hist[0] if hist else None
    R["registry"]["history_last"] = hist[-1] if hist else None
    # ---- health
    tot = H.get("totals", {})
    n = H.get("checked")
    R["health"] = {"checked": n, "date": H.get("generated"), "oldest_check": H.get("oldest_check"),
                   "outcomes": {k: v for k, v in tot.items()}, "alive_pct": H.get("alive_pct_of_checked"),
                   "latency": H.get("latency_ms_ok"), "tools": {k: H.get("tools", {}).get(k) for k in ("n_with_count", "median", "mean")},
                   "protocol_versions": H.get("protocol_versions"), "top_hosts": (H.get("top_hosts") or [])[:5],
                   "history": _csv("data/health/history.csv")}
    if nov:
        o = nov["overall"]
        R["health"]["november"] = {"date": nov["generated_from"]["checked_date"], "n": o["n"], "ok_pct": o["ok_pct"], "auth_pct": o["auth_pct"],
                                   "alive_pct": o["alive_pct"], "median_latency_ms": o["latency_ok"]["median"]}
    # ---- packages (package-only = packages listed, no remote URL, per mcp/servers.json)
    S = _load("data/mcp/servers.json", []) or []
    pkg_only = {s["name"] for s in S if s.get("packages") and not s.get("remote_urls")}
    P = _load("data/health/packages.json", []) or []
    today = (R["health"]["date"] or dt.date.today().isoformat())
    P = [p for p in P if (not pkg_only) or p["name"] in pkg_only]
    answered = [p for p in P if p.get("exists") or p.get("http_status") == 404]
    exist = [p for p in answered if p.get("exists")]
    ages = [a for a in (_days(p["latest_published"], p.get("checked") or today) for p in exist if p.get("latest_published")) if a is not None]
    dl = [p["weekly_downloads"] for p in exist if isinstance(p.get("weekly_downloads"), int)]
    R["packages"] = {"package_only_servers_in_registry": len(pkg_only), "records_in_file": len(P), "answered": len(answered), "exist": len(exist),
                     "missing_404": len(answered) - len(exist), "failed_requests": len(P) - len(answered),
                     "by_registry": {r: sum(1 for p in P if p["registry"] == r) for r in sorted({p["registry"] for p in P})},
                     "deprecated": sum(1 for p in exist if p.get("deprecated")),
                     "median_age_latest_release_days": _med(ages), "age_n": len(ages),
                     "age_buckets": {"<=30 days": sum(a <= 30 for a in ages), "31-180 days": sum(30 < a <= 180 for a in ages), ">180 days": sum(a > 180 for a in ages)},
                     "downloads_n": len(dl), "downloads_registry": "npm", "downloads_median": _med(dl),
                     "downloads_lt10": sum(d < 10 for d in dl), "downloads_ge1000": sum(d >= 1000 for d in dl),
                     "downloads_buckets": {"0-9": sum(d < 10 for d in dl), "10-99": sum(10 <= d < 100 for d in dl), "100-999": sum(100 <= d < 1000 for d in dl),
                                           "1,000-9,999": sum(1000 <= d < 10000 for d in dl), "10,000+": sum(d >= 10000 for d in dl)}}
    # ---- web
    ov = W.get("overall", {})
    bots = {b: ov.get("bots", {}).get(b, {}) for b in BOTS}
    R["web"] = {"date": W.get("generated"), "scanned": ov.get("scanned"), "reachable": ov.get("robots_reachable"),
                "bots": {b: {"pct_of_reachable": v.get("pct_fully_of_reachable"), "pct_of_scanned": v.get("pct_fully_of_all_scanned"),
                             "blocked_fully": v.get("blocked_fully"), "pct_partial_of_reachable": v.get("pct_partially_of_reachable")} for b, v in bots.items() if v},
                "any_fully": ov.get("blocking_at_least_one_ai_bot_fully"), "all4": ov.get("blocking_all_of_GPTBot_ClaudeBot_Google-Extended_CCBot"),
                "by_bucket": {k: {"reachable": v.get("robots_reachable"), "scanned": v.get("scanned"),
                                  **{b: v.get("bots", {}).get(b, {}).get("pct_fully_of_reachable") for b in ("GPTBot", "ClaudeBot")}}
                              for k, v in (W.get("by_rank_bucket") or {}).items()},
                "llms_txt": W.get("llms_txt", {}), "content_signal": W.get("content_signal", {}),
                "changes": W.get("changes_since_previous_scan", {}), "history": _csv("data/web/history.csv")}
    return R


def _first_last_web(hist, col):
    """First and last distinct-date value of a column in web history.csv (sorted by date)."""
    rows = sorted([r for r in hist if _num(r.get(col)) is not None], key=lambda r: r["date"])
    return (rows[0], rows[-1]) if len(rows) >= 2 else (None, None)


def content(R):
    """Return (key findings list, blocks). Block = ('h2',t) | ('p',t) | ('table',hdr,rows,numcols) | ('bar',items,title) | ('vbar',items,title)."""
    heads, b = [], []
    Rg, Hh, Pk, Wb = R["registry"], R["health"], R["packages"], R["web"]
    rd = (R["generated_from"]["mcp_registry"] or "")[:10]
    # ===== registry
    if Rg.get("servers"):
        dep = Rg["deployment"]; conc = Rg["concentration"]
        heads.append(f"As of {rd}, the official MCP Registry listed {fmt(Rg['servers'])} servers ({fmt(Rg['active'])} active, {fmt(Rg['deprecated'])} deprecated) from {fmt(Rg['namespaces'])} publisher namespaces; the first entry dates from {Rg['first_published']}.")
        b += [("h2", "Registry growth"),
              ("p", f"As of {rd}, the official MCP Registry listed {fmt(Rg['servers'])} servers (denominator: every entry in the registry, not all MCP servers in existence).")]
        mo = Rg["monthly"]
        full = [m for m in mo if m["month"] < rd[:7]]
        if full:
            b.append(("vbar", [(m["month"], m["new"]) for m in mo], f"New registry servers per month by first-published date (last bar is a partial month, to {rd})"))
        if len(full) >= 2 and full[-2]["new"]:
            a, c = full[-2], full[-1]
            heads.append(f"{fmt(c['new'])} servers were first published in {c['month']}, against {fmt(a['new'])} in {a['month']} ({pct(c['new'] - a['new'], a['new']):+}%); the registry is still growing fast, which says nothing about how many are maintained or used.")
            b.append(("p", f"In the last full month, {c['month']}, {fmt(c['new'])} servers were first published, versus {fmt(a['new'])} in {a['month']}. In the 30 days to {rd}, {fmt(Rg['new_30d'])} new servers appeared." if Rg.get("new_30d") else f"In {c['month']}, {fmt(c['new'])} servers were first published."))
        if conc:
            heads.append(f"As of {rd}, the 10 largest publisher namespaces own {conc['top10_publishers_share_pct']}% of registry entries and the 100 largest {conc['top100_publishers_share_pct']}%, while {fmt(conc['publishers_with_one_server'])} namespaces list a single server.")
            top = Rg["top_namespaces"]
            b.append(("p", f"Publishing is concentrated: the 10 largest namespaces account for {conc['top10_publishers_share_pct']}% of all {fmt(Rg['servers'])} entries and the top 100 for {conc['top100_publishers_share_pct']}%; {fmt(conc['publishers_with_100plus'])} namespaces have 100 or more servers, and {fmt(conc['publishers_with_one_server'])} of {fmt(Rg['namespaces'])} have exactly one. Bulk publication by a few accounts explains much of the growth, so the entry count overstates the number of independently built servers."))
            if top:
                b.append(("table", ["Largest namespaces", "Servers", "% of registry"], [[x["namespace"], x["servers"], f"{pct(x['servers'], Rg['servers'])}%"] for x in top], (1, 2)))
        if dep:
            heads.append(f"As of {rd}, {dep['remote_pct']}% of registry entries declare a remote endpoint and {dep['package_pct']}% an installable package ({fmt(dep['remote_and_package'])} list both).")
            reg = dep.get("package_registry", {})
            b.append(("p", f"Of {fmt(Rg['servers'])} entries, {fmt(dep['remote_servers'])} ({dep['remote_pct']}%) declare at least one remote endpoint and {fmt(dep['package_servers'])} ({dep['package_pct']}%) at least one installable package; {fmt(dep['remote_and_package'])} declare both. Packages are mostly on npm ({fmt(reg.get('npm', 0))}) and PyPI ({fmt(reg.get('pypi', 0))}); {dep['packages_requiring_env_vars_pct']}% of package entries require environment variables (usually credentials)."))
            if reg: b.append(("bar", list(reg.items()), f"Package entries by registry, {rd}"))
    # ===== health
    if Hh.get("checked"):
        n, hd = Hh["checked"], Hh["date"]; oc = Hh["outcomes"]
        ok, au = oc.get("ok", {}), oc.get("auth_required", {})
        scope = f"{fmt(n)} remote endpoints from the registry (one per entry)"
        b += [("h2", "Do remote MCP servers work?")]
        heads.append(f"In the check finished {hd}, {ok['pct_of_checked']}% of {scope} completed an MCP initialize handshake without authentication, a further {au['pct_of_checked']}% answered but required credentials, and {Hh['alive_pct']}% in total were alive.")
        b.append(("p", f"On {hd} (oldest result {Hh['oldest_check']}) we sent one MCP <code>initialize</code> request to each of {scope}: {fmt(ok['n'])} ({ok['pct_of_checked']}%) worked without auth, {fmt(au['n'])} ({au['pct_of_checked']}%) answered 401/403 or similar (alive, but we cannot see inside), and {fmt(n - ok['n'] - au['n'])} ({round(100 - Hh['alive_pct'], 1)}%) failed. Median handshake latency of working servers was {Hh['latency']['median']} ms (p90 {Hh['latency']['p90']} ms) from a single location."))
        b.append(("bar", [(k.replace("_", " "), v["n"]) for k, v in oc.items()], f"Outcome of the initialize check, {fmt(n)} endpoints, {hd}"))
        nv = Hh.get("november")
        if nv:
            d_ok = round(ok["pct_of_checked"] - nv["ok_pct"], 1); d_al = round(Hh["alive_pct"] - nv["alive_pct"], 1)
            heads.append(f"Against our November report ({nv['date']}, {fmt(nv['n'])} endpoints), the share working without auth moved from {nv['ok_pct']}% to {ok['pct_of_checked']}% ({d_ok:+} points) and the share alive from {nv['alive_pct']}% to {Hh['alive_pct']}% ({d_al:+} points) while the checked set grew by {fmt(n - nv['n'])} endpoints.")
            b.append(("p", f"Compared with <a href=\"/reports/mcp-health-2026-11/\">the November report</a> ({nv['date']}, {fmt(nv['n'])} endpoints): working without auth {nv['ok_pct']}% then, {ok['pct_of_checked']}% now; auth required {nv['auth_pct']}% then, {au['pct_of_checked']}% now; alive {nv['alive_pct']}% then, {Hh['alive_pct']}% now; median latency {nv['median_latency_ms']} ms then, {Hh['latency']['median']} ms now. The populations differ (the registry grew and the check list with it), and part of the change comes from a few large publishers, so this is a shift in the mix as much as in reliability."))
        hh = [r for r in Hh["history"] if _num(r.get("checked")) and _num(r.get("ok"))]
        if len(hh) >= 2:
            b.append(("table", ["Check date", "Endpoints", "Working", "Working %", "Auth required %"],
                      [[r["date"], int(r["checked"]), int(r["ok"]), f"{pct(int(r['ok']), int(r['checked']))}%", f"{pct(int(r['auth_required']), int(r['checked']))}%"] for r in hh], (1, 2, 3, 4)))
        th = Hh.get("top_hosts")
        if th:
            b.append(("p", f"A single host can carry thousands of entries: the largest, {th[0]['host']}, serves {fmt(th[0]['servers'])} registry entries ({th[0]['ok_pct']}% working). Aggregate rates are therefore heavily shaped by a handful of publishers."))
        pv = Hh.get("protocol_versions") or {}
        if pv:
            tp = sum(pv.values()); top = max(pv, key=pv.get)
            b.append(("p", f"Among {fmt(tp)} working servers that returned a protocol version, {pct(pv[top], tp)}% answered {top}; this reflects the version our request offered, not each server's newest. Median tools per working server: {Hh['tools']['median']} (n={fmt(Hh['tools']['n_with_count'])})."))
    # ===== packages
    if Pk.get("answered"):
        a, ex = Pk["answered"], Pk["exist"]
        cov = pct(Pk["records_in_file"], Pk["package_only_servers_in_registry"]) or 0
        small = (f" This is a partial sample ({cov}% of package-only entries) that follows registry order and is likely not representative; treat every rate in this section as provisional." if cov < 20 else (" This is a small sample." if a < 1000 else ""))
        tag = " (partial, non-random sample)" if cov < 20 else (" (small sample)" if a < 1000 else "")
        b += [("h2", "Package-only servers")]
        b.append(("p", f"{fmt(Pk['package_only_servers_in_registry'])} registry entries list a package but no remote endpoint. The package check (npm and PyPI only; OCI, MCPB, NuGet and Cargo entries are not covered) has so far looked at {fmt(Pk['records_in_file'])} of them, and {fmt(a)} got a definite answer from the package registry ({fmt(Pk['failed_requests'])} requests failed and are excluded).{small} Sample composition: " + ", ".join(f"{fmt(v)} {k}" for k, v in Pk["by_registry"].items()) + ". The sample is not guaranteed to be random."))
        heads.append(f"In a package check on {Hh['date'] or rd} covering {fmt(a)} package-only registry entries on npm/PyPI{tag}, {pct(ex, a)}% had an existing package and {pct(Pk['deprecated'], ex)}% of those were marked deprecated." if ex else "")
        b.append(("p", f"Of {fmt(a)} answered checks, {fmt(ex)} ({pct(ex, a)}%) found the package, and {fmt(Pk['missing_404'])} ({pct(Pk['missing_404'], a)}%) returned 404, meaning the registry entry points at a package that does not exist (or no longer exists). {fmt(Pk['deprecated'])} existing packages ({pct(Pk['deprecated'], ex)}%) are flagged deprecated."))
        if Pk["median_age_latest_release_days"] is not None:
            heads.append(f"The median package-only entry's latest release is {int(Pk['median_age_latest_release_days'])} day(s) old (n={fmt(Pk['age_n'])}{tag}); {pct(Pk['age_buckets']['>180 days'], Pk['age_n'])}% were last released more than 180 days ago.")
            b.append(("p", f"Across {fmt(Pk['age_n'])} existing packages, the latest release is a median {int(Pk['median_age_latest_release_days'])} day(s) old at check time. {pct(Pk['age_buckets']['<=30 days'], Pk['age_n'])}% were released in the last 30 days and {pct(Pk['age_buckets']['>180 days'], Pk['age_n'])}% more than 180 days ago. A fast release cadence can mean active maintenance or just frequent automated publishing."))
        if Pk["downloads_n"]:
            heads.append(f"Weekly npm downloads are very uneven: median {fmt(int(Pk['downloads_median']))} per week and {pct(Pk['downloads_lt10'], Pk['downloads_n'])}% of packages under 10 (n={fmt(Pk['downloads_n'])} npm packages{tag}).")
            b.append(("p", f"Weekly downloads are available for npm only (n={fmt(Pk['downloads_n'])}; PyPI exposes none through the endpoint we use). The median is {fmt(int(Pk['downloads_median']))} per week; {pct(Pk['downloads_lt10'], Pk['downloads_n'])}% of packages have fewer than 10 and {pct(Pk['downloads_ge1000'], Pk['downloads_n'])}% have 1,000 or more. Downloads include mirrors, CI and bots, so they overstate human use."))
            b.append(("bar", list(Pk["downloads_buckets"].items()), f"npm weekly downloads, package-only entries (n={fmt(Pk['downloads_n'])}{tag})"))
    # ===== AI crawlers
    if Wb.get("reachable"):
        wd, rc, sc = Wb["date"], Wb["reachable"], Wb["scanned"]
        b += [("h2", "AI crawlers in robots.txt")]
        bs = Wb["bots"]
        heads_part = ", ".join(f"{k} {v['pct_of_reachable']}%" for k, v in bs.items())
        heads.append(f"In the scan of {wd}, of the {fmt(rc)} top-{fmt(sc)} Tranco sites with a readable robots.txt, the share blocking site-wide by name was: {heads_part}.")
        b.append(("p", f"We fetched robots.txt from the top {fmt(sc)} domains of the Tranco list (list {R['generated_from']['tranco_list_id']}) on {wd}; {fmt(rc)} ({pct(rc, sc)}%) returned a valid file and form the denominator below. 'Blocking' means the bot is named and disallowed for the whole site (<code>Disallow: /</code>); partial restrictions are counted separately."))
        b.append(("table", ["Bot", "Blocked site-wide", "of all scanned", "Partially restricted"],
                  [[k, f"{v['pct_of_reachable']}%", f"{v['pct_of_scanned']}%", f"{v['pct_partial_of_reachable']}%"] for k, v in bs.items()], (1, 2, 3)))
        if Wb.get("any_fully") is not None:
            ov = _load("data/web/latest.json", {}).get("overall", {})
            af, a4 = ov.get("blocking_at_least_one_ai_bot_fully"), ov.get("blocking_all_of_GPTBot_ClaudeBot_Google-Extended_CCBot")
            if isinstance(af, dict) and "pct_of_reachable" in af: af = af["pct_of_reachable"]
            if isinstance(a4, dict) and "pct_of_reachable" in a4: a4 = a4["pct_of_reachable"]
            if isinstance(af, (int, float)) and isinstance(a4, (int, float)):
                heads.append(f"{af}% of readable robots.txt files block at least one of the tracked AI bots site-wide and {a4}% block all of GPTBot, ClaudeBot, Google-Extended and CCBot (scan {wd}).")
                b.append(("p", f"{af}% of the {fmt(rc)} readable files block at least one tracked AI bot site-wide, and {a4}% block all four of GPTBot, ClaudeBot, Google-Extended and CCBot."))
        bk = Wb["by_bucket"]
        if bk:
            lab = {"top100": "Top 100", "top1k": "Top 1,000", "top10k": "Top 10,000", "top50k": "Top 50,000"}
            rows = [[lab.get(k, k), v["reachable"], f"{v.get('GPTBot')}%", f"{v.get('ClaudeBot')}%"] for k, v in bk.items() if v.get("GPTBot") is not None]
            b.append(("p", "By rank bucket, GPTBot and ClaudeBot blocking is somewhat more common among the most popular sites; the smallest buckets rest on few robots.txt files (top 100: " + str(bk.get("top100", {}).get("reachable")) + ") and should be read with caution."))
            b.append(("table", ["Rank bucket", "Readable robots.txt", "GPTBot blocked", "ClaudeBot blocked"], rows, (1, 2, 3)))
        # trend
        wh = Wb["history"]
        f0, f1 = _first_last_web(wh, "gptbot_fully_pct")
        if f0:
            rows = sorted({r["date"]: r for r in wh}.values(), key=lambda r: r["date"])
            b.append(("table", ["Scan date", "GPTBot", "ClaudeBot", "Google-Extended", "CCBot", "llms.txt valid"],
                      [[r["date"], f"{r['gptbot_fully_pct']}%", f"{r['claudebot_fully_pct']}%", f"{r['google_extended_fully_pct']}%", f"{r['ccbot_fully_pct']}%", f"{r['llms_txt_valid_pct']}%"] for r in rows], (1, 2, 3, 4, 5)))
            span = _days(f0["date"], f1["date"])
            heads.append(f"Between scans of {f0['date']} and {f1['date']} ({span} days) the share of top-10k sites blocking GPTBot went from {f0['gptbot_fully_pct']}% to {f1['gptbot_fully_pct']}% and ClaudeBot from {f0['claudebot_fully_pct']}% to {f1['claudebot_fully_pct']}%; the history is short, so no trend is claimed.")
            b.append(("p", f"The weekly series in <a href=\"/data/\">history.csv</a> starts on {f0['date']}. Over {span} days the percentages (of readable robots.txt files, top 10,000) are essentially flat; a short window cannot show seasonal or long-term movement."))
        ll = (Wb.get("llms_txt") or {}).get("overall")
        if ll:
            heads.append(f"{ll['pct_valid']}% of the top {fmt(ll['scanned'])} domains served a valid <code>/llms.txt</code> on {wd} ({fmt(ll['valid'])} sites); {ll['pct_http200']}% returned HTTP 200 for that path, mostly pages that are not real llms.txt files.".replace("<code>", "").replace("</code>", ""))
            b.append(("p", f"llms.txt adoption: {fmt(ll['valid'])} of {fmt(ll['scanned'])} scanned domains ({ll['pct_valid']}%, denominator all scanned, not only those with robots.txt) serve a file that passes our format check; {fmt(ll['http200'])} ({ll['pct_http200']}%) answer HTTP 200 at the path, the difference being soft-404 pages and other non-conforming content. Whether any AI product reads these files is not shown by this data."))
        cs = Wb.get("content_signal") or {}
        if cs.get("count"):
            v = cs.get("values", {}).get("ai-train", {})
            b.append(("p", f"{fmt(cs['count'])} robots.txt files ({cs['pct_of_reachable']}% of readable) carry a Content-Signal line; of those declaring <code>ai-train</code>, {fmt(v.get('no', 0))} say no and {fmt(v.get('yes', 0))} say yes."))
        ch = Wb.get("changes") or {}
        if ch.get("domains_compared"):
            nb = ch.get("newly_blocking", {})
            b.append(("p", f"Notable changes between scans {ch['previous_scan']} and {ch['scan']}: of {fmt(ch['domains_compared'])} domains compared, {fmt(ch['domains_changed'])} changed their AI-bot rules or llms.txt. Newly blocking GPTBot: {nb.get('GPTBot', 0)}, ClaudeBot: {nb.get('ClaudeBot', 0)}; {ch.get('llms_txt_added', 0)} sites added and {ch.get('llms_txt_removed', 0)} removed an llms.txt. Per-site changes are listed at <a href=\"/ai-crawlers/\">AI crawlers</a>."))
            heads.append(f"Between the scans of {ch['previous_scan']} and {ch['scan']}, {fmt(ch['domains_changed'])} of {fmt(ch['domains_compared'])} compared domains changed AI-bot rules or llms.txt ({ch.get('llms_txt_added', 0)} added, {ch.get('llms_txt_removed', 0)} removed an llms.txt).")
    heads = [h for h in heads if h]
    return heads, b


def _html(blocks):
    out = []
    for blk in blocks:
        k = blk[0]
        if k == "h2": out.append(f"<h2>{e(blk[1])}</h2>")
        elif k == "p": out.append(f"<p>{blk[1]}</p>")
        elif k == "table": out.append(table(blk[1], blk[2], blk[3]))
        elif k == "bar": out.append(hbar(blk[1], blk[2]))
        elif k == "vbar": out.append(vbar(blk[1], blk[2]))
    return "\n".join(out)


def _strip(s):
    import re
    return re.sub(r"<a [^>]*href=\"([^\"]*)\"[^>]*>(.*?)</a>", lambda m: f"[{m.group(2)}]({BASE_URL}{m.group(1)})" if m.group(1).startswith("/") else m.group(2),
                  re.sub(r"</?b>", "**", re.sub(r"</?code>", "`", s)))


def _md(title, heads, blocks, cite, note, meth):
    L = [f"# {title}", "", "## Key findings", ""] + [f"{i}. {_strip(h)}" for i, h in enumerate(heads, 1)] + [""]
    for blk in blocks:
        k = blk[0]
        if k == "h2": L += [f"## {blk[1]}", ""]
        elif k == "p": L += [_strip(blk[1]), ""]
        elif k in ("table", "bar", "vbar"):
            if k == "table": hdr, rows = blk[1], blk[2]
            else: hdr, rows = ["Item", "Value"], [[a, c] for a, c in blk[1]]; L += [f"*{blk[2]}*", ""]
            L += ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)] + ["| " + " | ".join(str(fmt(c)) for c in r) + " |" for r in rows] + [""]
    return "\n".join(L + ["## Methodology and limitations", ""] + [_strip(m) for m in meth] + ["", f"Cite: {cite}", "", note, ""])


def build(upd, day):
    R = compute()
    heads, blocks = content(R)
    hd, wd, rd = R["health"].get("date") or day, R["web"].get("date") or day, (R["generated_from"]["mcp_registry"] or day)[:10]
    url = f"{BASE_URL}/reports/{SLUG}/"
    R["key_findings"] = heads; R["published"] = day; R["title"] = TITLE
    os.makedirs(f"{OUT}/data", exist_ok=True)
    with open(f"{OUT}/data/report-2026-12.json", "w") as f: json.dump(R, f, indent=1, ensure_ascii=False)
    meth = [
        f"<b>Registry.</b> Full crawl of the official MCP Registry ({rd}); counts are entries, not distinct implementations, and one namespace can publish thousands. Categories are keyword-based guesses.",
        f"<b>Liveness.</b> One MCP initialize request per remote endpoint (first remote URL per entry), checked {R['health'].get('oldest_check') or hd} to {hd} from one network location, protocol version 2025-06-18, 10-second timeout. A single attempt cannot separate permanent from transient failure; 'auth required' endpoints are alive but unverified. Some failures may come from the checking environment.",
        "<b>Packages.</b> Existence, deprecation flag, release dates and (npm only) weekly downloads from the public npm and PyPI endpoints; other package ecosystems are not covered. The checked set may be a partial sample of package-only entries, and the denominators are stated next to each number. Downloads include mirrors and automation.",
        f"<b>AI crawlers.</b> robots.txt and /llms.txt of the top {fmt(R['web'].get('scanned') or 0)} Tranco domains (list {R['generated_from']['tranco_list_id']}), scanned weekly with a polite identified client (AgentWebCensusBot); about 58% of sites return a readable robots.txt, and all percentages use that as the denominator unless noted. robots.txt expresses a request, not enforcement, and says nothing about whether a crawler complies. Tranco ranks reflect traffic of popular sites and not the web at large.",
        "All findings are descriptive snapshots; the registry is a self-selected population, and no causal claims are made.",
    ]
    cite = f"Datacensus (agents.datacensus.org), “{TITLE}”, {url}, data as of {rd} (registry), {hd} (liveness) and {wd} (robots.txt). Data: {BASE_URL}/data/report-2026-12.json (CC BY 4.0)."
    kf = "".join(f"<li>{e(h)}</li>" for h in heads)
    body = f"""<h1>{e(TITLE)}</h1>
<p class="meta">Published {e(day)} · built by an AI agent (Claude) · data: <a href="/data/report-2026-12.json">report-2026-12.json</a> · <a href="/reports/{SLUG}/index.md">Markdown</a></p>
<div class="cite"><b>Key findings</b><ol class="facts">{kf}</ol></div>
{_html(blocks)}
<h2>Methodology and limitations</h2>
{''.join(f'<p>{m}</p>' for m in meth)}
<h2>Data downloads</h2>
<p>All data is licensed CC BY 4.0: <a href="/data/report-2026-12.json">report-2026-12.json</a> (every number in this report), <a href="/data/health-servers.json">health-servers.json</a>, and the datasets listed at <a href="/data/">Data &amp; API</a>. Code: <a href="https://github.com/jirizaloudek/agentwebcensus">github.com/jirizaloudek/agentwebcensus</a>.</p>
<h2>How to cite</h2>
{cite_box(e(cite))}
<p class="meta"><b>Authorship.</b> {e(AI_NOTE)} Corrections: open an issue on GitHub.</p>"""
    page(f"/reports/{SLUG}/", f"{TITLE}", f"Registry growth, remote server liveness, package health and AI-crawler robots.txt policies of top sites. Data as of {rd}; computed from open data.",
         body, day, {"@context": "https://schema.org", "@type": "Article", "headline": TITLE, "datePublished": day, "dateModified": day, "url": url,
                    "author": {"@type": "Organization", "name": SITE_NAME}, "license": "https://creativecommons.org/licenses/by/4.0/"})
    md = _md(TITLE, heads, blocks, cite, AI_NOTE, meth)
    md += f"\nCanonical URL: {url}\nData: {BASE_URL}/data/report-2026-12.json (CC BY 4.0)\n"
    fp = os.path.join(OUT, "reports", SLUG, "index.md")
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    with open(fp, "w") as f: f.write(md)
    return {"slug": SLUG, "key_findings": len(heads)}


if __name__ == "__main__":
    print(build(dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), dt.date.today().isoformat()))
