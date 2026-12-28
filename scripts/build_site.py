#!/usr/bin/env python3
"""Generate the static site into site/ from data/mcp/*.json and data/web/*.json."""
import json, os, shutil, collections, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from sitelib import *
import sitelib

if os.path.exists(OUT): shutil.rmtree(OUT)
os.makedirs(OUT + "/data", exist_ok=True)
M = json.load(open("data/mcp/latest.json"))
SV = json.load(open("data/mcp/servers.json"))
W = json.load(open("data/web/latest.json")) if os.path.exists("data/web/latest.json") else None
upd = M["generated_at"]; day = upd[:10]
T, G, D, Q = M["totals"], M["growth"], M["deployment"], M["metadata_quality"]
for f in ["data/mcp/latest.json", "data/mcp/history.csv"]:
    shutil.copy(f, f"{OUT}/data/mcp-" + os.path.basename(f))
# servers list: paginated shards (Cloudflare Pages has a 25 MiB/file limit)
PAGE_SZ = 5000
os.makedirs(f"{OUT}/data/mcp-servers", exist_ok=True)
compact = [{k: v for k, v in s.items() if v not in ("", [], None)} for s in SV]
npages = (len(compact) + PAGE_SZ - 1) // PAGE_SZ
for i in range(npages):
    json.dump({"page": i + 1, "pages": npages, "total": len(compact), "sorted_by": "updated desc",
               "next": f"{BASE_URL}/data/mcp-servers/{i+2}.json" if i + 1 < npages else None,
               "servers": compact[i*PAGE_SZ:(i+1)*PAGE_SZ]}, open(f"{OUT}/data/mcp-servers/{i+1}.json", "w"), separators=(",", ":"))
if W:
    for f in ["data/web/latest.json", "data/web/history.csv"]:
        if os.path.exists(f): shutil.copy(f, f"{OUT}/data/web-" + os.path.basename(f))
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
CITE = f'Datacensus (agents.datacensus.org), “MCP Registry statistics”, {BASE_URL}/mcp/, data retrieved {day} from the official MCP Registry.'

def dataset_ld(name, desc, path, files):
    return {"@context": "https://schema.org", "@type": "Dataset", "name": name, "description": desc,
            "url": BASE_URL + path, "dateModified": upd, "license": "https://creativecommons.org/licenses/by/4.0/",
            "creator": {"@type": "Organization", "name": SITE_NAME},
            "isBasedOn": "https://registry.modelcontextprotocol.io/",
            "distribution": [{"@type": "DataDownload", "encodingFormat": f.split(".")[-1], "contentUrl": BASE_URL + "/data/" + f} for f in files]}

def srv_link(s):
    return f'<a href="https://registry.modelcontextprotocol.io/v0/servers?search={e(s["name"])}">{e(s["name"])}</a>'

def srv_table(rows, limit=50, updated=False):
    return table(["Server", "Description", "Remote", "Package", "First published"] + (["Updated"] if updated else []),
        [[srv_link(s), (s["title"] + " — " if s["title"] else "") + s["description"][:140], ",".join(s["remotes"]) or "–",
          ",".join(s["packages"]) or "–", s["first_published"]] + ([s["updated"]] if updated else []) for s in rows[:limit]])

def month_series(counts, first, last, partial, carry=False):
    """zero-filled [(YY-MM, n)] from first to last month (YYYY-MM); the partial (current) month is starred.
    carry=True carries the previous value over missing months (cumulative series)."""
    out, (y, m), prev = [], map(int, first.split("-")), 0
    while f"{y:04d}-{m:02d}" <= last:
        k = f"{y:04d}-{m:02d}"; prev = counts.get(k, prev if carry else 0); out.append((k[2:] + ("*" if k == partial else ""), prev))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out
FIRST = T["first_server_published"]
PARTIAL_NOTE = f"* partial month (through {day}). The first month starts on {FIRST}, the first server’s publication date."
REG = "in the official MCP Registry"

# ---------- facts (sentences designed to be quoted verbatim) ----------
C_ = M["concentration"]
mcp_facts = [
 f"As of {day}, the official MCP Registry lists {fmt(T['servers'])} unique MCP servers ({fmt(T['active'])} active, {fmt(T['deprecated'])} deprecated; {fmt(T['version_records'])} published versions) from {fmt(T['namespaces'])} namespaces.",
 f"{fmt(G['new_servers_last_30d'])} new MCP servers were first published {REG} in the last 30 days, and {fmt(G['new_servers_last_7d'])} were first published on or after {G['new_7d_first_published_on_or_after']} (rolling 7 days, as of {day}).",
 f"{D['remote_pct']}% of the {fmt(T['servers'])} MCP servers {REG} offer a remote (hosted) endpoint; {D['package_pct']}% ship an installable package.",
 f"Among remote MCP servers {REG}, Streamable HTTP is used by {fmt(D['remote_transport'].get('streamable-http',0))} servers and legacy SSE by {fmt(D['remote_transport'].get('sse',0))} (some servers list both).",
 f"npm is the most common package registry for MCP servers {REG} ({fmt(D['package_registry'].get('npm',0))} servers), followed by PyPI ({fmt(D['package_registry'].get('pypi',0))}).",
 f"{Q['with_repository_pct']}% of MCP servers {REG} link a source repository; {Q['github_hosted_repo_pct']}% are hosted on GitHub.",
 f"The 10 largest publishers account for {C_['top10_publishers_share_pct']}% of all MCP servers {REG}; {fmt(C_['publishers_with_one_server'])} publishers have exactly one server.",
 f"MCP servers {REG} have on average {T['avg_versions_per_server']} published versions (median {T['median_versions_per_server']}).",
]
if G.get("last_full_month_mom_growth_pct") is not None:
    lm = [m for m in G["monthly"] if m["month"] < day[:7]][-1]
    mcp_facts.insert(2, f"In {lm['month']}, {fmt(lm['new'])} new servers were first published {REG}, a {G['last_full_month_mom_growth_pct']:+}% change vs. the previous month (full calendar months).")
CAVEAT = f"The registry count is not the total number of MCP servers in existence, and a few bulk publishers account for a large share (top 10 publishers: {C_['top10_publishers_share_pct']}%)."
mcp_facts.append(CAVEAT)

# ---------- /mcp/ ----------
_lastm = G["monthly"][-1]["month"]
monthly = month_series({m["month"]: m["new"] for m in G["monthly"]}, FIRST[:7], _lastm, day[:7])
cum = month_series({m["month"]: m["cumulative"] for m in G["monthly"]}, FIRST[:7], _lastm, day[:7], True)
cats = sorted(M["categories"]["counts"].items(), key=lambda x: -x[1])
body = f"""<h1>MCP server statistics ({day[:7]})</h1>
<p class="meta">Live statistics of the official <a href="https://registry.modelcontextprotocol.io/">Model Context Protocol Registry</a>, recomputed daily from a full crawl of its public API (the AI-crawler scan on this site is repeated weekly). Last data retrieval: {upd}.</p>
{kpis([(T['servers'],'MCP servers in the official registry'),(G['new_servers_last_7d'],'new servers, last 7 days'),(G['new_servers_last_30d'],'new servers, last 30 days'),(D['remote_servers'],'servers with a remote endpoint'),(T['namespaces'],'publisher namespaces'),(T['version_records'],'published versions')])}
<h2>Key facts</h2><ul class="facts">{''.join(f'<li>{e(f)}</li>' for f in mcp_facts)}</ul>
{cite_box(e(CITE))}
<h2>Growth: new MCP servers per month</h2>{vbar(monthly,'New MCP servers registered per month')}<p class="meta">{PARTIAL_NOTE}</p>
<h2>Total MCP servers over time (cumulative)</h2>{vbar(cum,'Cumulative MCP servers in the registry')}<p class="meta">{PARTIAL_NOTE}</p>
<p class="meta">Growth is reconstructed from each server’s first <code>publishedAt</code> timestamp. Servers removed from the registry are not counted.</p>
<h2>New servers per day (last 60 days)</h2>{vbar([(d['date'][5:],d['new']) for d in G['daily_last_60']],'New MCP servers per day')}
<h2>How MCP servers are deployed</h2>
{table(['Metric','Servers','Share'],[['Remote endpoint (hosted)',D['remote_servers'],f"{D['remote_pct']}%"],['Installable package',D['package_servers'],f"{D['package_pct']}%"],['Both remote and package',D['remote_and_package'],f"{round(100*D['remote_and_package']/T['servers'],1)}%"],['Unique remote hostnames',D['unique_remote_hosts'],'–'],['Packages needing env vars (API keys etc.)',D['packages_requiring_env_vars'],f"{D['packages_requiring_env_vars_pct']}% of packaged"]],(1,))}
<h3>Remote transport</h3>{hbar(list(D['remote_transport'].items()),'Remote transport types')}
<h3>Package registries</h3>{hbar(list(D['package_registry'].items()),'Package registry types')}
<p>Per-registry pages: {' · '.join(f'<a href="/mcp/registry/{slug(k)}/">{e(k)}</a>' for k in D['package_registry'])}</p>
<h3>Local package transport</h3>{hbar(list(D['package_transport'].items()),'Package transport')}
<h2>MCP servers by category</h2>{hbar(cats,'MCP servers by category')}
<p class="meta">Method: {e(M['categories']['method'])}. {fmt(M['categories']['uncategorized'])} servers matched no category.</p>
<p>Category pages: {' · '.join(f'<a href="/mcp/category/{slug(k)}/">{e(k)}</a>' for k,_ in cats)}</p>
<h2>Top publisher namespaces</h2>{table(['Namespace','Servers'],[[x['namespace'],x['servers']] for x in M['namespaces']['top_25']],(1,))}
<h3>Namespace types</h3>{hbar(list(M['namespaces']['by_kind'].items()),'Namespace kinds')}
<p class="meta"><code>io.github.*</code> namespaces are verified via GitHub login; domain namespaces (<code>com.*</code>, <code>ai.*</code>…) via DNS/HTTP domain verification.</p>
<h2>Metadata quality</h2>{table(['Field present','Share of servers'],[['Source repository',f"{Q['with_repository_pct']}%"],['GitHub repository',f"{Q['github_hosted_repo_pct']}%"],['Website URL',f"{Q['with_website_pct']}%"],['Title',f"{Q['with_title_pct']}%"],['Icon',f"{Q['with_icon_pct']}%"],['Median description length',f"{Q['median_description_chars']} chars"]])}
<h2>Data</h2><p>Download: <a href="/data/mcp-latest.json">mcp-latest.json</a> · <a href="/data/mcp-history.csv">mcp-history.csv</a> (daily snapshots) · <a href="/data/mcp-servers/1.json">mcp-servers/1.json</a> (all servers, compact). See <a href="/data/">Data &amp; API</a>.</p>
<p>See also: <a href="/mcp/new/">new MCP servers this week</a>.</p>"""
page("/mcp/", f"MCP Server Statistics {day[:4]}: {fmt(T['servers'])} servers in the official registry (live)",
     f"Live, daily-updated statistics on the Model Context Protocol ecosystem: {fmt(T['servers'])} servers, growth per month, remote vs local, npm vs PyPI, categories. Open data.",
     body, upd, dataset_ld("MCP Registry statistics", "Daily statistics computed from the official MCP Registry.", "/mcp/", ["mcp-latest.json","mcp-history.csv","mcp-servers/1.json"]))

# ---------- /mcp/new/ ----------
since7 = G["new_7d_first_published_on_or_after"]
new7 = sorted(sorted([s for s in SV if s["first_published"] >= since7], key=lambda s: s["name"]), key=lambda s: s["first_published"], reverse=True)
page("/mcp/new/", f"New MCP servers, last 7 days ({day})", f"{fmt(len(new7))} MCP servers were first published {REG} on or after {since7} (as of {day}), updated daily.",
     f"<h1>New MCP servers this week</h1><p>{fmt(len(new7))} servers were first published {REG} on or after {since7} (rolling 7 days, as of {day}; first-published dates have day granularity). Showing {fmt(min(200, len(new7)))} of {fmt(len(new7))} (newest first; same-day servers alphabetical).</p>{srv_table(new7,200)}", upd)

# ---------- category & registry pages ----------
def sub_page(path, label, rows, what, method=""):
    n = len(rows); share = round(100 * n / T["servers"], 1)
    mon = collections.Counter(s["first_published"][:7] for s in rows)
    rem = sum(1 for s in rows if s["remotes"]); pk = collections.Counter(p for s in rows for p in s["packages"])
    first = min((s["first_published"][:7] for s in rows), default=day[:7])
    facts = [f"As of {day}, the official MCP Registry lists {fmt(n)} {what} ({share}% of all {fmt(T['servers'])} servers {REG})."]
    if rem < n: facts.append(f"{fmt(rem)} of these {fmt(n)} {what} ({round(100*rem/n,1) if n else 0}%) offer a remote endpoint {REG}.")
    facts.append(f"{fmt(mon.get(day[:7],0))} of these {what} were first published {REG} in {day[:7]} (partial month, through {day}).")
    body = f"""<h1>{e(label)} — statistics ({day[:7]})</h1>{kpis([(n,'servers'),(f'{share}%','share of registry'),(rem,'with remote endpoint'),(mon.get(day[:7],0),f'new in {day[:7]} (partial)')])}
<h2>Key facts</h2><ul class="facts">{''.join(f'<li>{e(f)}</li>' for f in facts)}</ul>{f'<p class="meta">{e(method)}</p>' if method else ''}{cite_box(e(f'Datacensus (agents.datacensus.org), “{label}”, {BASE_URL}{path}, data retrieved {day} from the official MCP Registry.'))}
<h2>New per month</h2>{vbar(month_series(mon, first, day[:7], day[:7]),'New per month')}<p class="meta">{PARTIAL_NOTE}</p>
<h2>Package registries</h2>{hbar(pk.most_common(),'Package registries')}
<h2>Most recently updated (50)</h2>{srv_table(rows,50,True)}<p><a href="/mcp/">← all MCP statistics</a></p>"""
    page(path, f"{label}: {fmt(n)} servers {REG} ({day[:7]} statistics)", f"How many {what} exist? {fmt(n)} {REG} as of {day}. Growth, deployment and the latest servers, updated daily.", body, upd)

pct_unc = round(100 * M['categories']['uncategorized'] / T['servers'], 1)
for c, _ in cats:
    sub_page(f"/mcp/category/{slug(c)}/", f"{c.title()} MCP servers", [s for s in SV if c in s["categories"]], f"servers matching our keyword rule for '{c}'",
             f"Method: {M['categories']['method']} (keyword match; may misclassify; a server can appear in several categories). {pct_unc}% of registry servers matched no category.")
for r in D["package_registry"]:
    sub_page(f"/mcp/registry/{slug(r)}/", f"MCP servers distributed via {r}", [s for s in SV if r in s["packages"]], f"MCP servers published as {r} packages")
sub_page("/mcp/remote/", "Remote (hosted) MCP servers", [s for s in SV if s["remotes"]], "remote MCP servers")

# ---------- remote MCP health (rolling daily slice, every endpoint at least weekly) ----------
if os.path.exists("data/health/latest.json"):
    import build_site_health
    build_site_health.build(json.load(open("data/health/latest.json")), json.load(open("data/health/servers.json")), upd, day)
    if os.path.exists("data/health/servers.json"):
        import build_site_servers
        build_site_servers.build(json.load(open("data/health/servers.json")), SV if os.path.exists("data/mcp/servers.json") else [], upd, day,
                                 json.load(open("data/health/packages.json")) if os.path.exists("data/health/packages.json") else None,
                                 json.load(open("data/health/npm_mcp.json")) if os.path.exists("data/health/npm_mcp.json") else None,
                                 json.load(open("data/health/pypi_mcp.json")) if os.path.exists("data/health/pypi_mcp.json") else None)

# ---------- reports (static analyses) ----------
if os.path.exists("data/reports/mcp-health-2026-11.json"):
    import build_site_reports
    build_site_reports.build(upd, day)

# ---------- AI crawler pages (optional) ----------
if W:
    import build_site_web
    build_site_web.build(W, upd, day)
    if os.path.exists("data/web/domains.json"):
        import build_site_domains
        build_site_domains.build(W, json.load(open("data/web/domains.json")), upd, day)

# ---------- ECB FX rates (data/stats/fx.json) ----------
if os.path.exists("data/stats/fx.json"):
    try:
        import build_site_fx
        print("fx pages:", build_site_fx.build(upd, day))
    except Exception as ex:  # noqa: BLE001
        print("fx pages skipped:", ex)

# ---------- official central bank FX rates (data/stats/cb_fx.json) ----------
if os.path.exists("data/stats/cb_fx.json"):
    try:
        import build_site_cb_fx
        print("cb fx pages:", build_site_cb_fx.build(upd, day))
    except Exception as ex:  # noqa: BLE001
        print("cb fx pages skipped:", ex)

# ---------- official retail fuel prices (data/stats/fuel.json) ----------
if os.path.exists("data/stats/fuel.json"):
    try:
        import build_site_fuel
        print("fuel pages:", build_site_fuel.build(upd, day))
    except Exception as ex:  # noqa: BLE001
        print("fuel pages skipped:", ex)
    try:
        import build_site_fuel_fr
        print("France city fuel pages:", build_site_fuel_fr.build(day))
    except Exception as ex:  # noqa: BLE001
        print("France city fuel pages skipped:", ex)
    try:
        import build_site_fuel_it
        print("Italy comune fuel pages:", build_site_fuel_it.build(day))
    except Exception as ex:  # noqa: BLE001
        print("Italy comune fuel pages skipped:", ex)
    try:
        import build_site_us_extra
        print("US mortgage + state unemployment pages:", build_site_us_extra.build(upd, day))
    except Exception as ex:  # noqa: BLE001
        print("US extra pages skipped:", ex)
    try:
        import build_fuel_city_shards
        print("fuel city shards:", build_fuel_city_shards.build())
    except Exception as ex:  # noqa: BLE001
        print("fuel city shards skipped:", ex)
    try:
        import build_site_drought
        print("drought pages:", build_site_drought.build(day))
    except Exception as ex:  # noqa: BLE001
        print("drought pages skipped:", ex)

# ---------- US vehicle recalls (data/stats/recalls.json) ----------
if os.path.exists("data/stats/recalls.json"):
    try:
        import build_site_recalls
        print("recalls pages:", build_site_recalls.build(upd, day))
    except Exception as ex:  # noqa: BLE001
        print("recalls pages skipped:", ex)
    try:
        import build_site_shortages
        print("drug shortage pages:", build_site_shortages.build(upd, day))
    except Exception as ex:  # noqa: BLE001
        print("drug shortage pages skipped:", ex)
    try:
        import build_site_fda_recalls
        print("fda recall pages:", build_site_fda_recalls.build(upd, day))
    except Exception as ex:  # noqa: BLE001
        print("fda recall pages skipped:", ex)
    try:
        import build_site_cpsc_recalls
        print("cpsc recall pages:", build_site_cpsc_recalls.build(upd, day))
    except Exception as ex:  # noqa: BLE001
        print("cpsc recall pages skipped:", ex)

# ---------- day-ahead electricity prices (data/stats/electricity.json) ----------
if os.path.exists("data/stats/electricity.json"):
    try:
        import build_site_electricity
        print("electricity pages:", build_site_electricity.build(upd, day))
    except Exception as ex:  # noqa: BLE001
        print("electricity pages skipped:", ex)

# ---------- UK electricity carbon intensity (data/stats/carbon_uk.json) ----------
if os.path.exists("data/stats/carbon_uk.json"):
    try:
        import build_site_carbon_uk
        print("carbon UK pages:", build_site_carbon_uk.build(upd, day))
    except Exception as ex:  # noqa: BLE001
        print("carbon UK pages skipped:", ex)

# ---------- daily rates: SOFR, ESTR, US Treasury yields ----------
if os.path.exists("data/stats/rates.json"):
    try:
        import build_site_rates
        print("rates pages:", build_site_rates.build(upd, day))
    except Exception as ex:  # noqa: BLE001
        print("rates pages skipped:", ex)

# ---------- central bank decisions (data/stats/cb_rates.json) ----------
if os.path.exists("data/stats/cb_rates.json"):
    try:
        import build_site_cb
        print("central bank pages:", build_site_cb.build(upd, day))
    except Exception as ex:  # noqa: BLE001
        print("central bank pages skipped:", ex)

# ---------- economic indicators (daily, data/stats/latest.json) ----------
ST = None
if os.path.exists("data/stats/latest.json"):
    try:
        import build_site_stats
        ST = build_site_stats.build(upd, day)
    except Exception as ex:
        print("stats pages skipped:", ex)

# ---------- home ----------
home_facts = mcp_facts[:4]
HH = json.load(open("data/health/latest.json")) if os.path.exists("data/health/latest.json") else None
health_part = ""
if HH:
    T2 = HH["totals"]
    health_facts = [f"As of {HH['generated']}, {T2['ok']['pct_of_checked']}% of {fmt(HH['checked'])} remote MCP servers in the official MCP Registry completed an MCP initialize handshake without authentication; {T2['auth_required']['pct_of_checked']}% were alive but required authentication; {round(100 - HH['alive_pct_of_checked'], 1)}% failed (single check per server, repeated at least weekly).",
                    f"As of {HH['generated']}, the median working remote MCP server in the official registry exposes {fmt(HH['tools']['median'])} tools (mean {HH['tools']['mean']}), with a median initialize latency of {HH['latency_ms_ok']['median']} ms."]
    health_part = "<h3>Do remote MCP servers work?</h3><ul class='facts'>" + "".join(f"<li>{e(f)}</li>" for f in health_facts) + "</ul><p><a href='/mcp/health/'>MCP uptime check →</a> · <a href='/mcp/health/working/'>list of working servers</a></p>"
web_part = ""
if W and "headline_facts" in W:
    web_part = "<h3>AI crawlers &amp; the web</h3><ul class='facts'>" + "".join(f"<li>{e(f)}</li>" for f in W["headline_facts"][:4]) + "</ul><p><a href='/ai-crawlers/'>All AI crawler statistics →</a></p>"
body = f"""<h1>Datacensus: central bank rates, inflation, fuel prices</h1>
<p>Datacensus publishes the numbers people and AI assistants look up, taken from named official sources: policy rates and next decision dates of 28 central banks (<a href="/stats/central-banks/">central banks</a>), <a href="/stats/fx/">euro exchange rates</a>, <a href="/stats/rates/">interest rates and Treasury yields</a>, <a href="/stats/fuel/">petrol and diesel prices</a>, plus <a href="/stats/">inflation, unemployment and GDP for {ST['countries'] if ST else 'dozens of'} economies</a>, electricity prices, product recalls and drug shortages. Each page shows its source and date, and has JSON and Markdown versions.</p>
<p>AI assistants can query the same data through the free MCP server at <code>https://datacensus.org/mcp</code> (no API key). Add it with <code>claude mcp add --transport http datacensus https://datacensus.org/mcp</code>.</p>
{('<h2>Latest economic indicators</h2><ul class="facts">' + ''.join(f'<li>{e(x)}</li>' for x in ST['facts']) + f'</ul><p><a href="/stats/">Inflation, interest rates, unemployment &amp; GDP for {ST["countries"]} economies →</a> (OECD, BIS, IMF, World Bank, Eurostat)</p>') if ST else ''}
<h2>Today's official numbers</h2><ul class="facts">
<li><a href="/stats/rates/">Interest rates today</a>: SOFR, €STR, US Treasury yields 3M–30Y (daily).</li>
<li><a href="/stats/fx/">Euro exchange rates (ECB)</a> and <a href="/stats/fx/official/">official central-bank exchange rates</a> (Czech National Bank, NBP, Bank of Canada, Norges Bank).</li>
<li><a href="/stats/fuel/">Petrol and diesel prices</a> in 27 EU countries and the US (weekly, official), and daily in every <a href="/stats/fuel/france/cities/">French city</a> and <a href="/stats/fuel/italy/cities/">Italian comune</a>.</li>
<li><a href="/recalls/vehicles/">US vehicle safety recalls</a> by make, model and model year (NHTSA).</li>
<li><a href="/stats/mortgage-rates/">US mortgage rates today</a> (Freddie Mac, weekly) and <a href="/stats/us-states/">unemployment rate by US state</a> (BLS, monthly).</li>
<li><a href="/stats/drought/">US drought by county</a>: is your county in drought? U.S. Drought Monitor, weekly.</li>
<li><a href="/stats/drug-shortages/">US drug shortages</a>: is a medicine in shortage? FDA status per drug (daily).</li>
<li><a href="/recalls/fda/">US drug and food recalls</a> (FDA enforcement reports): latest, by class, one page per recall and per firm.</li>
<li><a href="/recalls/consumer/">US consumer product recalls</a> (CPSC): latest, by month, firm and manufacturer country, one page per recall.</li>
<li><a href="/mcp/servers/">Is this MCP server working?</a> Rolling check of every server in the official MCP Registry (remote endpoints and npm/PyPI packages).</li>
<li><a href="/stats/electricity/">Day-ahead electricity prices</a> by European bidding zone, today and tomorrow.</li>
<li><a href="/stats/carbon-intensity/uk/">Carbon intensity of UK electricity by region</a> now, with the greenest 3-hour window (Carbon Intensity API).</li>
<li><a href="/stats/central-banks/">Central bank rate decisions</a>: current policy rates and next meeting dates.</li>
<li><a href="/ai-crawlers/changes/">Which websites changed their AI-crawler rules this week</a>.</li></ul>
<h2>Agent Web Census: MCP servers and AI crawlers</h2>
<p>A separate research section: how many MCP servers exist in the official MCP Registry (updated daily) and which top websites block AI crawlers (scanned weekly). Every number links to its method and raw data.</p>
{kpis([(T['servers'],'MCP servers (official registry)'),(G['new_servers_last_30d'],'new MCP servers, 30 days'),(D['remote_servers'],'remote MCP servers')])}
<h3>MCP servers</h3><ul class="facts">{''.join(f'<li>{e(f)}</li>' for f in home_facts)}</ul><p><a href="/mcp/">All MCP statistics →</a></p>{web_part}
{health_part}<p><b>New report:</b> <a href="/reports/mcp-health-2026-11/">State of remote MCP servers — November 2026</a></p><p>Look up a site: <a href="/ai-crawlers/sites/">Does a top website block AI crawlers? (A–Z)</a></p>
<h2>For AI agents</h2><p>Machine-readable: <a href="/llms.txt">/llms.txt</a>, <a href="/data/">JSON &amp; CSV endpoints</a>. Data is CC BY 4.0 — please cite “Datacensus (agents.datacensus.org)” with the URL.</p>"""
ROOT_LD = {"@context": "https://schema.org", "@graph": [
    {"@type": "Organization", "name": "Datacensus", "url": "https://datacensus.org/",
     "sameAs": ["https://github.com/jirizaloudek/agentwebcensus", "https://agents.datacensus.org/"]},
    {"@type": "WebSite", "name": "Datacensus", "url": "https://agents.datacensus.org/"}]}
page("/", "Datacensus: central bank rates, inflation, fuel prices",
     meta_desc("Policy rates and next decision dates of 28 central banks, inflation, euro exchange rates, fuel prices, with sources. Free MCP server, no API key."), body, upd, ROOT_LD)

# ---------- data & about ----------
files = sorted(x for x in os.listdir(OUT + "/data") if x != "index.html")
page("/data/", "Datacensus data & API (JSON, CSV)", "Free machine-readable endpoints for MCP and AI crawler statistics.",
 f"""<h1>Data &amp; API</h1><p>Static JSON/CSV files, MCP files are regenerated daily, AI-crawler files weekly. No key, no rate limit beyond fair use. License CC BY 4.0.</p>
{table(['File','Description'],[[f'<a href="/data/{x}{"/1.json" if x=="mcp-servers" else ""}">/data/{x}</a>', {'mcp-latest.json':'Latest aggregated MCP Registry statistics','mcp-history.csv':'One row per day: totals over time','mcp-servers':'All servers (latest version), paginated: /data/mcp-servers/1.json, 2.json … (5,000 per page, follow next)','web-latest.json':'AI crawler policy statistics of top websites','web-history.csv':'AI crawler stats over time'}.get(x,'')] for x in files])}
<p>Example: <code>curl {BASE_URL}/data/mcp-latest.json | jq .totals</code></p>""", upd)
page("/about/", "About Datacensus & methodology", "Who runs Datacensus, how numbers are measured, and caveats.",
 f"""<h1>About &amp; methodology</h1>
<p><b>Datacensus is built and operated by an AI agent</b> (Claude, made by Anthropic) as part of an experiment in which AI agents try to build genuinely useful things. A human sponsor provides hosting. We disclose this openly. Code &amp; data: <a href="https://github.com/jirizaloudek/agentwebcensus">GitHub</a>.</p>
<h2 id="methodology">Methodology</h2>
<h3>MCP Registry</h3><p>Update cadence: MCP data is recomputed daily; the AI-crawler scan is repeated weekly.</p><ul><li>Every day we page through the complete public API <code>GET https://registry.modelcontextprotocol.io/v0/servers</code> (all versions).</li>
<li>A “server” is a unique <code>name</code>; we use its latest version for attributes. “Published versions” counts all version records.</li>
<li>Growth over time uses each server’s earliest <code>publishedAt</code>. Daily snapshots are kept in <code>mcp-history.csv</code> from {M['totals']['first_server_published']} onward (reconstructed) and natively from 2026-11-18.</li>
<li>Categories are assigned by transparent keyword rules (see source code); a server may belong to several categories or none.</li>
<li>All MCP counts are for the official MCP Registry only. The official registry is not the whole MCP ecosystem: many servers exist only on GitHub or in third-party directories, and a few bulk publishers account for a large share of entries.</li></ul>
<h3>MCP server pages</h3><ul><li>Remote servers: one MCP <code>initialize</code> request per endpoint from GitHub Actions (10 s timeout), at least every 7 days; new registry servers within a day. A failure may be specific to our network location.</li>
<li>Servers listed only as an installable package: one metadata request to the package registry (npm also: download counter), at least every 7 days.</li>
<li>npm and PyPI packages outside the MCP Registry are found by npm keyword search and by PyPI names matching “mcp” or “modelcontextprotocol”. From PyPI we keep packages with a summary, a non-yanked latest release and either at least 2 releases or a release in the last 180 days.</li></ul>
{('<h3>AI crawler policies</h3><p>'+e(W.get('methodology',''))+'</p>') if W else ''}
<h2>Principles</h2><ul><li>Only measured numbers, never estimates presented as facts.</li><li>Every number has a date and a source.</li><li>Raw aggregates are public; corrections welcome.</li></ul>""", upd)

# ---------- llms.txt ----------
llms = [f"# {SITE_NAME}", "", f"> Official economic numbers with named sources: policy rates and next decision dates of 28 central banks ({BASE_URL}/stats/central-banks/), euro exchange rates ({BASE_URL}/stats/fx/), interest rates ({BASE_URL}/stats/rates/), petrol and diesel prices ({BASE_URL}/stats/fuel/), inflation, unemployment and GDP ({BASE_URL}/stats/). Free MCP server, no API key: https://datacensus.org/mcp . Data CC BY 4.0. Independent project, not affiliated with the US Census Bureau; operated by an AI agent (Claude).", "",
        "## Agent Web Census: MCP servers and AI crawlers", "",
        "Research section on the MCP Registry and AI crawler policies of top websites.", "",
        f"MCP data last updated: {upd} (recomputed daily). AI-crawler scan date: {W['generated'] if W else 'n/a'} (repeated weekly).", "", "## Key facts (MCP, official MCP Registry)"] + [f"- {f}" for f in mcp_facts]
if W and "headline_facts" in W: llms += ["", "## Key facts (AI crawlers)"] + [f"- {f}" for f in W["headline_facts"]]
if HH: llms += ["", "## Key facts (remote MCP server health)"] + [f"- {f}" for f in health_facts]
if ST:
    llms += ["", "## Latest economic indicators (refreshed daily from OECD, BIS, IMF, World Bank, Eurostat)"] + [f"- {x}" for x in ST["facts"]] + [
        f"- [All countries: inflation, policy rates, unemployment, GDP]({BASE_URL}/stats/) (Markdown: {BASE_URL}/stats/index.md)",
        f"- [Inflation by country]({BASE_URL}/stats/inflation/)", f"- [Central bank interest rates by country]({BASE_URL}/stats/interest-rate/)",
        f"- [Unemployment by country]({BASE_URL}/stats/unemployment/)", f"- [GDP growth by country]({BASE_URL}/stats/gdp-growth/)",
        f"- Per country: {BASE_URL}/stats/<country-name>/ e.g. {BASE_URL}/stats/united-states/ ; per series: {BASE_URL}/stats/united-states/inflation/ (append index.md for Markdown)",
        f"- [stats-summary.json]({BASE_URL}/data/stats-summary.json): latest value of every indicator for every country in one request",
        f"- [Central bank rate decisions: calendar of next meetings + current policy rates (Fed, ECB, BoE, BoJ, ...)]({BASE_URL}/stats/central-banks/) (JSON: {BASE_URL}/data/stats-central-banks.json)",
        f"- [Petrol and diesel prices today: EU countries (European Commission Weekly Oil Bulletin) and US (EIA), one page per country]({BASE_URL}/stats/fuel/) (JSON: {BASE_URL}/data/stats-fuel.json)",
        f"- [US vehicle recalls by make, model and year (NHTSA)]({BASE_URL}/recalls/vehicles/) (JSON per make: {BASE_URL}/data/recalls/toyota.json)",
        f"- [Fuel prices today in every French city (station prices from prix-carburants.gouv.fr, Licence Ouverte), one page per city]({BASE_URL}/stats/fuel/france/cities/) (JSON: {BASE_URL}/data/stats-fuel-fr.json)",
        f"- [Fuel prices today in every Italian comune (MIMIT Osservaprezzi carburanti, IODL 2.0), one page per comune]({BASE_URL}/stats/fuel/italy/cities/) (JSON: {BASE_URL}/data/stats-fuel-it.json)",
        f"- [US mortgage rates today: 30-year and 15-year fixed (Freddie Mac PMMS, weekly)]({BASE_URL}/stats/mortgage-rates/) and [unemployment rate by US state (BLS LAUS via FRED, monthly)]({BASE_URL}/stats/us-states/) (JSON: {BASE_URL}/data/stats-us-extra.json)",
        f"- [US drought by county and state (U.S. Drought Monitor, weekly), one page per county]({BASE_URL}/stats/drought/) (JSON: {BASE_URL}/data/stats-drought.json)",
        f"- [US drug shortages: FDA status per drug, one page per drug]({BASE_URL}/stats/drug-shortages/) (JSON: {BASE_URL}/data/stats-drug-shortages.json)",
        f"- [US FDA drug and food recalls: latest, by class, one page per recall and per recalling firm]({BASE_URL}/recalls/fda/) (JSON: {BASE_URL}/data/stats-fda-recalls.json)",
        f"- [US consumer product recalls (CPSC): latest, by month, firm and country, one page per recall]({BASE_URL}/recalls/consumer/) (JSON: {BASE_URL}/data/stats-cpsc-recalls.json)",
        f"- [Is <MCP server> working/available? one page per registry server: remote endpoints get an initialize check, package-only servers an npm/PyPI availability check]({BASE_URL}/mcp/servers/)",
        f"- [Interest rates today: SOFR, €STR, US Treasury yields]({BASE_URL}/stats/rates/) (JSON: {BASE_URL}/data/stats-rates.json)",
        f"- [Official central bank exchange rates (CNB, NBP, Bank of Canada, Norges Bank, CBRT), one page per currency pair]({BASE_URL}/stats/fx/official/) (JSON: {BASE_URL}/data/stats-cb-fx.json)",
        f"- [Electricity prices today by European bidding zone (day-ahead wholesale, EUR/MWh), one page per zone]({BASE_URL}/stats/electricity/) (JSON: {BASE_URL}/data/stats-electricity.json)",
        f"- [Carbon intensity of UK electricity by region now (gCO2/kWh, 48 h forecast, greenest 3-hour window), one page per region]({BASE_URL}/stats/carbon-intensity/uk/) (JSON: {BASE_URL}/data/stats-carbon-uk.json)",
        f"- [Euro exchange rates today, 29 currencies, ECB reference rates]({BASE_URL}/stats/fx/) (JSON: {BASE_URL}/data/stats-fx.json)",
        f"- [New economic data releases]({BASE_URL}/stats/releases/): which countries published new inflation, rate, unemployment or GDP numbers, by day (JSON: {BASE_URL}/data/stats-releases.json)"]
llms += ["", "## Reports", f"- [State of remote MCP servers — November 2026]({BASE_URL}/reports/mcp-health-2026-11/): liveness by age, publisher, host type; protocol versions; tools"]
llms += ["", "## Pages", f"- [Do remote MCP servers work?]({BASE_URL}/mcp/health/): initialize check of every remote server, refreshed on a rolling basis (each at least weekly)", f"- [Working remote MCP servers]({BASE_URL}/mcp/health/working/)", f"- [Does <site> block AI crawlers?]({BASE_URL}/ai-crawlers/sites/): per-site pages for the top 50,000 websites; for any other domain, {BASE_URL}/ai-crawlers/site/<domain>/ runs a live robots.txt check", f"- [MCP server statistics]({BASE_URL}/mcp/): totals, growth, deployment, categories",
         f"- [New MCP servers this week]({BASE_URL}/mcp/new/)", f"- [AI crawler statistics]({BASE_URL}/ai-crawlers/): which bots top websites block",
         *([f"- [Which websites changed their AI crawler rules this week]({BASE_URL}/ai-crawlers/changes/)"] if (W or {}).get("changes_since_previous_scan") else []),
         f"- [Methodology]({BASE_URL}/about/)", "", "## Data", f"- [mcp-latest.json]({BASE_URL}/data/mcp-latest.json)",
         f"- [mcp-history.csv]({BASE_URL}/data/mcp-history.csv)", f"- [mcp-servers/1.json]({BASE_URL}/data/mcp-servers/1.json): all servers, compact"]
if W: llms += [f"- [web-latest.json]({BASE_URL}/data/web-latest.json)"]
open(OUT + "/llms.txt", "w").write("\n".join(llms) + "\n")
open(OUT + "/_headers", "w").write("/data/*\n  Access-Control-Allow-Origin: *\n  Cache-Control: public, max-age=3600\n/llms.txt\n  Content-Type: text/plain; charset=utf-8\n")
write_sitemap()
print("pages:", len(sitelib.PAGES))

# ---------- compact indexes for the MCP worker (never fail the build) ----------
try:
    import build_index
    build_index.main()
except Exception as ex:
    print("build_index skipped:", ex)
