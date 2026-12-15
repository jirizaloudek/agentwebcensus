"""Per-server liveness pages: /mcp/server/<slug>/ ("Is <server> MCP server working?") and the A-Z index /mcp/servers/.
Deterministic on purpose: page HTML depends only on health records + registry text, never on the daily build timestamp (IndexNow hashes pages)."""
import re
from collections import OrderedDict
from sitelib import *

PER_INDEX = 500
WORDS = {"ok": "Working", "auth_required": "Auth required", "http_error": "HTTP error", "timeout": "Timeout", "dns_error": "DNS error",
         "tls_error": "TLS error", "conn_error": "Connection error", "invalid_response": "Invalid response"}
FAIL = {"http_error": "an HTTP error", "timeout": "a timeout (no answer within 10 s)", "dns_error": "a DNS error (hostname did not resolve)",
        "tls_error": "a TLS/certificate error", "conn_error": "a connection error", "invalid_response": "a response that was not a valid MCP initialize result"}
RANK = {"ok": 0, "auth_required": 1}  # best outcome first; failures after

def slugify(n):
    return re.sub(r"[^a-z0-9.-]+", "-", n.lower()).strip("-.") or "server"

def trunc(s, n=500):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"

def ms(v): return f"{v} ms" if v is not None else "–"

def answer(name, eps):
    best = min(eps, key=lambda r: (RANK.get(r["outcome"], 2), r["url"]))
    o, d = best["outcome"], best["checked"]
    multi = f" (best of {len(eps)} endpoints)" if len(eps) > 1 else ""
    if o == "ok":
        t = best.get("tools_count")
        s = f"Yes — on {d} its remote endpoint answered an MCP initialize handshake" + (f" in {best['latency_ms']} ms" if best.get("latency_ms") is not None else "")
        s += f" and reported {t} tool{'s' if t != 1 else ''}." if t is not None else "."
        return s[:-1] + multi + "." if multi else s, "Yes"
    if o == "auth_required":
        h = f"HTTP {best['http_status']}" if best.get("http_status") else "an authentication challenge"
        return f"Requires authentication — on {d} it returned {h} without credentials{multi}; that usually means it is up but needs a key.", "Needs auth"
    extra = f" (HTTP {best['http_status']})" if o == "http_error" and best.get("http_status") else ""
    all_bad = "every endpoint" if len(eps) > 1 else "the endpoint"
    return f"No — on {d} {all_bad} failed with {FAIL.get(o, o)}{extra}. This was a single attempt and may be transient.", "No"

def build(health_servers, registry_servers, upd, day, packages=None, npm_mcp=None, pypi_mcp=None):
    reg = {s["name"]: s for s in (registry_servers or [])}
    groups = OrderedDict()
    for r in sorted(health_servers, key=lambda r: (r["name"], r["url"])):
        groups.setdefault(r["name"], []).append(r)
    used, entries = set(), []
    for name, eps in groups.items():
        sl = base = slugify(name); i = 2
        while sl in used:
            sl = f"{base}-{i}"; i += 1
        used.add(sl); entries.append((name, sl, eps))
    pk_entries = []  # package-only servers (no remote endpoint): availability of the npm/PyPI package
    for p in sorted(packages or [], key=lambda r: r["name"]):
        if p["name"] in groups: continue
        sl = base = slugify(p["name"]); i = 2
        while sl in used:
            sl = f"{base}-{i}"; i += 1
        used.add(sl); pk_entries.append((p["name"], sl, p))
    for name, sl, p in pk_entries:
        package_page(name, sl, p, reg.get(name) or {})
    npm_entries = []  # npm MCP servers found by keyword search that are NOT in the official registry
    npm_day = (npm_mcp or {}).get("fetched") or day
    for p in sorted((npm_mcp or {}).get("packages") or [], key=lambda r: r["name"]):
        sl = base = "npm-" + slugify(p["name"]); i = 2
        while sl in used:
            sl = f"{base}-{i}"; i += 1
        used.add(sl); npm_entries.append((p["name"], sl, p))
    for name, sl, p in npm_entries:
        npm_page(name, sl, p, npm_day)
    pypi_entries = []  # PyPI packages matching MCP by name that are NOT in the official registry
    pypi_day = (pypi_mcp or {}).get("fetched") or day
    for p in sorted((pypi_mcp or {}).get("packages") or [], key=lambda r: r["name"].lower()):
        sl = base = "pypi-" + slugify(p["name"]); i = 2
        while sl in used:
            sl = f"{base}-{i}"; i += 1
        used.add(sl); pypi_entries.append((p["name"], sl, p))
    for name, sl, p in pypi_entries:
        pypi_page(name, sl, p, p.get("checked") or pypi_day)
    for name, sl, eps in entries:
        m = reg.get(name) or {}
        title = (m.get("title") or "").strip() or name
        day_ = max(r["checked"] for r in eps)
        ans, short = answer(name, eps)
        oks = [r for r in eps if r["outcome"] == "ok"]
        lat = [r["latency_ms"] for r in oks if r.get("latency_ms") is not None]
        tools = [r["tools_count"] for r in oks if r.get("tools_count") is not None]
        k = [(WORDS.get(min(eps, key=lambda r: (RANK.get(r["outcome"], 2), r["url"]))["outcome"], "?"), "outcome on " + day_),
             (len(eps), "endpoint" + ("s" if len(eps) != 1 else "") + " checked"), (ms(min(lat)) if lat else "–", "initialize latency"), (max(tools) if tools else "–", "tools reported")]
        rows = [[r["url"], WORDS.get(r["outcome"], r["outcome"]), r.get("http_status") if r.get("http_status") is not None else "–", ms(r.get("latency_ms")),
                 r["tools_count"] if r.get("tools_count") is not None else "–", r.get("protocol_version") or "–"] for r in eps]
        rows = [[e(str(c)) if i == 0 else c for i, c in enumerate(r)] for r in rows]
        meta = [f"<li>Registry name: <code>{e(name)}</code></li>"]
        if m.get("description"): meta.append(f"<li>Description (from the registry, not verified by us): {e(trunc(m['description']))}</li>")
        for key, lab in (("repository", "Repository"), ("website", "Website")):
            v = m.get(key)
            if isinstance(v, dict): v = v.get("url")
            if isinstance(v, str) and v.startswith(("https://", "http://")):
                meta.append(f'<li>{lab}: <a href="{e(v)}" rel="nofollow noopener">{e(trunc(v, 200))}</a></li>')
        if m.get("version"): meta.append(f"<li>Version: {e(trunc(m['version'], 60))}</li>")
        from urllib.parse import quote
        meta.append(f'<li><a href="https://registry.modelcontextprotocol.io/v0/servers?search={quote(name, safe="")}" rel="nofollow noopener">Look up in the official MCP Registry</a></li>')
        pv = [r for r in eps if r.get("prev_checked")]
        prevh = ""
        if pv:
            r0 = max(pv, key=lambda r: r["prev_checked"])
            same = "unchanged" if r0["prev_outcome"] == r0["outcome"] else "changed"
            prevh = f'<p>Previous check on {e(r0["prev_checked"])}: {e(WORDS.get(r0["prev_outcome"], str(r0["prev_outcome"])))} ({same}).</p>'
        CITE = f"Datacensus (agents.datacensus.org), “Is {title} MCP server working?”, {BASE_URL}/mcp/server/{sl}/, liveness check of {day_}."
        body = f"""<h1>Is {e(title)} MCP server working?</h1>
<p><b>{e(ans)}</b></p>{prevh}
{kpis(k)}
<h2>Endpoints checked</h2>{table(['URL', 'Outcome', 'HTTP status', 'Latency', 'Tools', 'Protocol version'], rows, (2, 3, 4))}
<h2>About this server</h2><ul class="facts">{''.join(meta)}</ul>
<p class="meta"><b>Note:</b> this is a single check from GitHub Actions, repeated at least every 7 days (new registry servers within a day) (one MCP initialize request per endpoint, 10 s timeout), not continuous monitoring. A failure may be transient or specific to our network location; “auth required” means we could not test further without credentials. See <a href="/mcp/health/">MCP liveness statistics</a>, the <a href="/mcp/servers/">list of all checked servers</a> and the <a href="/about/#methodology">methodology</a>.</p>
{cite_box(e(CITE))}"""
        page(f"/mcp/server/{sl}/", f"Is {title} MCP server working? ({short}, checked {day_})",
             trunc(f"{ans} Rolling liveness check (at least weekly) of the remote MCP server {name} from the official MCP Registry.", 300), body, day_,
             {"@context": "https://schema.org", "@type": "WebPage", "name": f"Is {title} MCP server working?", "url": f"{BASE_URL}/mcp/server/{sl}/",
              "dateModified": day_, "about": {"@type": "SoftwareApplication", "name": title, "applicationCategory": "MCP server"},
              "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": BASE_URL}})
    # ---- A-Z index, paginated ----
    allent = sorted([(n, sl, WORDS.get(min(eps, key=lambda r: (RANK.get(r["outcome"], 2), r["url"]))["outcome"], "?")) for n, sl, eps in entries] +
                    [(n, sl, pk_short(p)[1]) for n, sl, p in pk_entries] + [(n, sl, "npm package (not in registry)") for n, sl, p in npm_entries] +
                    [(n, sl, "PyPI package (not in registry)") for n, sl, p in pypi_entries])
    pages = [allent[i:i + PER_INDEX] for i in range(0, len(allent), PER_INDEX)] or [[]]
    N = len(allent); lastd = max([r["checked"] for r in health_servers] + [p["checked"] for _, _, p in pk_entries] + ([npm_day] if npm_entries else []) + ([pypi_day] if pypi_entries else []), default=day)
    for pi, chunk in enumerate(pages, 1):
        path = "/mcp/servers/" if pi == 1 else f"/mcp/servers/page/{pi}/"
        trs = "".join(f'<tr><td><a href="/mcp/server/{sl}/">{e(n)}</a></td><td>{e(o)}</td></tr>' for n, sl, o in chunk)
        nav = " · ".join(([f'<a href="{"/mcp/servers/" if pi == 2 else f"/mcp/servers/page/{pi-1}/"}">← previous</a>'] if pi > 1 else []) +
                         ([f'<a href="/mcp/servers/page/{pi+1}/">next →</a>'] if pi < len(pages) else []))
        body = f"""<h1>Is this MCP server working? All {fmt(N)} servers checked</h1>
<p>Alphabetical list of the MCP servers from the official MCP Registry that we check on a rolling basis, plus npm and PyPI MCP packages found by keyword/name search that are not in the registry (latest check {lastd}): remote servers get an MCP initialize handshake, servers distributed only as an npm or PyPI package get a package-registry availability check (each at least weekly). Click a name for its dated answer. Page {pi} of {len(pages)}.</p>
<table><thead><tr><th>Server</th><th>Outcome</th></tr></thead><tbody>{trs}</tbody></table>
<p>{nav}</p>
<p class="meta">Single check per endpoint at least every 7 days from GitHub Actions, not continuous monitoring. <a href="/mcp/health/">← MCP liveness statistics</a> · <a href="/about/#methodology">methodology</a></p>"""
        page(path, f"Is this MCP server working? Status of {fmt(N)} MCP servers" + (f" (page {pi})" if pi > 1 else ""),
             f"Alphabetical list of {fmt(N)} MCP servers (remote endpoints and npm/PyPI packages) from the official registry with the result of our rolling liveness check ({lastd}).", body, lastd)
    return N


PKG_URL = {"npm": "https://www.npmjs.com/package/{}", "pypi": "https://pypi.org/project/{}/", "cargo": "https://crates.io/crates/{}",
           "nuget": "https://www.nuget.org/packages/{}", "mcpb": "{}"}
PKG_NAME = {"npm": "npm", "pypi": "PyPI", "cargo": "crates.io", "nuget": "NuGet", "mcpb": "MCP bundle (.mcpb)", "oci": "container registry"}


def pkg_url(p):
    if p["registry"] == "oci":
        img = p.get("image") or p["package"].rsplit(":", 1)[0]
        if img.startswith("docker.io/"): return "https://hub.docker.com/r/" + img[len("docker.io/"):].replace("library/", "_/", 1)
        return "https://" + img
    return PKG_URL[p["registry"]].format(p["package"])


def pk_short(p):
    if p.get("exists") and p.get("deprecated"): return "Deprecated", "Package deprecated" if p["registry"] == "npm" else "Package yanked"
    if p.get("exists"): return "Yes", "Package available"
    if p.get("exists") is False and p.get("http_status") == 404: return "No", "Package not found"
    return "Unknown", "Check failed"


def pk_answer(p):
    R, pkg, d = PKG_NAME[p["registry"]], p["package"], p["checked"]
    if p.get("exists") and p["registry"] == "oci":
        return f"Yes, the image is published — on {d} the container image {pkg} was available ({p.get('image', '').split('/')[0] or 'registry'} returned its manifest to an anonymous client). This server has no hosted endpoint; it runs locally in a container."
    if p.get("exists") and p["registry"] == "mcpb":
        sz = f", {p['size_bytes'] / 1e6:.1f} MB" if p.get("size_bytes") else ""
        return f"Yes, the bundle is downloadable — on {d} the MCP bundle file{(' for release ' + p['latest_version']) if p.get('latest_version') else ''} answered HTTP 200{sz}. This server has no hosted endpoint; the bundle is installed into a desktop MCP client."
    if p.get("exists"):
        s = f"on {d} the {R} package {pkg} was available: latest version {p.get('latest_version')}"
        if p.get("latest_published"): s += f", published {p['latest_published']}"
        if p.get("versions_count"): s += f" ({p['versions_count']} version{'s' if p['versions_count'] != 1 else ''}" + (f" since {p['created']}" if p.get("created") else " published") + ")"
        if p.get("weekly_downloads") is not None: s += f"; {fmt(p['weekly_downloads'])} npm downloads in the last 7 days"
        if p.get("recent_downloads_90d") is not None: s += f"; {fmt(p['recent_downloads_90d'])} downloads in the last 90 days"
        s += "."
        if p.get("deprecated"):
            return ("Probably not — " if p["registry"] == "npm" else "Probably not — ") + s[0].upper() + s[1:] + (" Its latest version is marked deprecated by the author." if p["registry"] == "npm" else " All files of its latest release are yanked.")
        return "Yes, the package is published — " + s + " This server has no hosted endpoint; it runs locally on your machine."
    if p.get("exists") is False and p.get("http_status") == 404:
        return f"No — on {d} the {R} package {pkg} listed in the MCP Registry was not found (HTTP 404){' (it was unpublished)' if p.get('unpublished') else ''}, so this server cannot be installed from {R} as registered."
    return f"Unknown — on {d} the {R} registry did not answer our request for {pkg}{' (HTTP ' + str(p['http_status']) + ')' if p.get('http_status') else ''}; we will retry on the next check."


def package_page(name, sl, p, m):
    title = (m.get("title") or "").strip() or name
    R, pkg, day_ = PKG_NAME[p["registry"]], p["package"], p["checked"]
    ans = pk_answer(p); short = pk_short(p)
    purl = pkg_url(p)
    k = [(short[1], "outcome on " + day_), (p.get("latest_version") or "–", "latest version"), (p.get("latest_published") or "–", "latest release"),
         (p.get("weekly_downloads") if p.get("weekly_downloads") is not None else (p.get("versions_count") or "–"),
          "downloads, last 7 days" if p.get("weekly_downloads") is not None else "versions published")]
    facts = [f'<li>Package: <a href="{e(purl)}" rel="nofollow noopener">{e(trunc(pkg, 160))}</a> ({R})</li>']
    for key, lab in (("latest_version", "Latest version"), ("latest_published", "Latest version published"), ("created", "First published on " + R),
                     ("versions_count", "Versions published"), ("license", "License (as declared in the package)"), ("node_engine", "Node.js engine requirement"),
                     ("requires_python", "Python requirement"), ("recent_downloads_90d", "crates.io downloads, last 90 days")):
        if p.get(key) not in (None, ""): facts.append(f"<li>{lab}: {e(fmt(p[key]) if isinstance(p[key], int) else str(p[key]))}</li>")
    if p.get("weekly_downloads") is not None: facts.append(f"<li>npm downloads, last 7 days: {fmt(p['weekly_downloads'])} (api.npmjs.org)</li>")
    if p.get("exists"):
        cmd = {"npm": f"npx -y {pkg}" if p.get("has_bin") else f"npm install {pkg}", "pypi": f"pip install {pkg}", "cargo": f"cargo install {pkg}",
               "oci": f"docker pull {pkg}"}.get(p["registry"])
        if cmd: facts.append(f"<li>Install (generic; follow the server's own README for configuration): <code>{e(cmd)}</code></li>")
    meta = [f"<li>Registry name: <code>{e(name)}</code></li>"]
    if m.get("description"): meta.append(f"<li>Description (from the registry, not verified by us): {e(trunc(m['description']))}</li>")
    v = m.get("repository")
    if isinstance(v, str) and v.startswith(("https://", "http://")):
        meta.append(f'<li>Repository: <a href="{e(v)}" rel="nofollow noopener">{e(trunc(v, 200))}</a></li>')
    if m.get("first_published"): meta.append(f"<li>First listed in the MCP Registry: {e(m['first_published'])}; registry versions: {e(str(m.get('versions', '?')))}</li>")
    from urllib.parse import quote
    meta.append(f'<li><a href="https://registry.modelcontextprotocol.io/v0/servers?search={quote(name, safe="")}" rel="nofollow noopener">Look up in the official MCP Registry</a></li>')
    prevh = ""
    if p.get("prev_checked"):
        ch = "unchanged" if p.get("prev_version") == p.get("latest_version") and p.get("prev_exists") == p.get("exists") else "changed"
        pv = f"version {p['prev_version']}" if p.get("prev_version") else ("available" if p.get("prev_exists") else "not available")
        prevh = f"<p>Previous check on {e(p['prev_checked'])}: {e(pv)} ({ch}).</p>"
    CITE = f"Datacensus (agents.datacensus.org), “Is {title} MCP server available?”, {BASE_URL}/mcp/server/{sl}/, package check of {day_}."
    body = f"""<h1>Is {e(title)} MCP server available?</h1>
<p><b>{e(ans)}</b></p>{prevh}
{kpis(k)}
<h2>Package check</h2><ul class="facts">{''.join(facts)}</ul>
<h2>About this server</h2><ul class="facts">{''.join(meta)}</ul>
<p class="meta"><b>Note:</b> this server is listed in the official MCP Registry only as an installable {R} package (no hosted endpoint), so we check the package, not a running server: one metadata request to the {R} registry{' plus the npm download counter' if p['registry'] == 'npm' else ''}, repeated at least every 7 days. We do not install or run the package, so we cannot say whether it works on your machine. See the <a href="/mcp/servers/">list of all checked servers</a>, <a href="/mcp/">MCP Registry statistics</a> and the <a href="/about/#methodology">methodology</a>.</p>
{cite_box(e(CITE))}"""
    page(f"/mcp/server/{sl}/", f"Is {title} MCP server available? ({short[1]}, {(('' if str(p['latest_version'])[:1] in 'vV' or not str(p['latest_version'])[:1].isdigit() else 'v') + str(p['latest_version'])[:40] + ', ') if p.get('latest_version') else ''}checked {day_})",
         trunc(f"{ans} Weekly {R} package check of the MCP server {name} from the official MCP Registry.", 300), body, day_,
         {"@context": "https://schema.org", "@type": "WebPage", "name": f"Is {title} MCP server available?", "url": f"{BASE_URL}/mcp/server/{sl}/",
          "dateModified": day_, "about": {"@type": "SoftwareApplication", "name": title, "applicationCategory": "MCP server",
                                          **({"softwareVersion": p["latest_version"]} if p.get("latest_version") else {}), "downloadUrl": purl},
          "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": BASE_URL}})


def npm_page(name, sl, p, day_):
    v = str(p.get("version") or "")
    vv = ("" if v[:1] in "vV" or not v[:1].isdigit() else "v") + v[:40]
    pub = p.get("date") or ""
    ans = (f"Yes, the package is published — on {day_} the npm package {name} was listed on npm (keyword search), not in the official MCP Registry: "
           f"latest version {v or '?'}" + (f", published {pub}" if pub else "") +
           (f"; {fmt(p['weekly'])} downloads in the last 7 days" if p.get("weekly") is not None else "") + ". "
           "This is a package listing, not a test of a running server.")
    k = [("Listed on npm", "outcome on " + day_), (v[:30] or "–", "latest version"), (pub or "–", "latest release"),
         (fmt(p["weekly"]) if p.get("weekly") is not None else "–", "downloads, last 7 days")]
    purl = p.get("npm") or "https://www.npmjs.com/package/" + name
    facts = [f'<li>Package: <a href="{e(purl)}" rel="nofollow noopener">{e(trunc(name, 160))}</a> (npm)</li>']
    if v: facts.append(f"<li>Latest version: {e(v[:40])}" + (f", published {e(pub)}" if pub else "") + "</li>")
    if p.get("weekly") is not None: facts.append(f"<li>npm downloads: {fmt(p['weekly'])} in the last 7 days" + (f", {fmt(p['monthly'])} in the last 30 days" if p.get("monthly") is not None else "") + "</li>")
    if p.get("dependents"): facts.append(f"<li>Dependent packages (npm search index): {e(str(p['dependents']))}</li>")
    facts.append(f"<li>Install (generic; follow the package's own README for configuration): <code>{e('npm install ' + name)}</code></li>")
    meta = []
    if p.get("description"): meta.append(f"<li>Description (from the package, not verified by us): {e(trunc(p['description'], 400))}</li>")
    if p.get("keywords"): meta.append(f"<li>Keywords: {e(trunc(', '.join(p['keywords'][:10]), 200))}</li>")
    for key, lab in (("repository", "Repository"), ("homepage", "Homepage")):
        u = p.get(key)
        if isinstance(u, str) and u.startswith(("https://", "http://")):
            meta.append(f'<li>{lab}: <a href="{e(u)}" rel="nofollow noopener">{e(trunc(u, 200))}</a></li>')
    CITE = f"Datacensus (agents.datacensus.org), “Is {name} MCP server available? (npm)”, {BASE_URL}/mcp/server/{sl}/, npm search index of {day_}."
    body = f"""<h1>Is {e(name)} MCP server available?</h1>
<p><b>{e(ans)}</b></p>
{kpis(k)}
<h2>Package</h2><ul class="facts">{''.join(facts)}</ul>
<h2>About this package</h2><ul class="facts">{''.join(meta)}</ul>
<p class="meta"><b>Note:</b> data from the npm search index on {e(day_)}; the npm registry listing, not a running server, was checked. The package was found by an npm keyword search for MCP servers and is not in the official MCP Registry. We do not install or run it, so we cannot say whether it works on your machine. See the <a href="/mcp/servers/">list of all servers</a>, <a href="/mcp/">MCP Registry statistics</a> and the <a href="/about/#methodology">methodology</a>.</p>
{cite_box(e(CITE))}"""
    page(f"/mcp/server/{sl}/", f"Is {name} MCP server available? (npm{', ' + vv if vv else ''})",
         trunc(f"{ans} Listed on npm (keyword search), not in the official MCP Registry.", 300), body, day_,
         {"@context": "https://schema.org", "@type": "WebPage", "name": f"Is {name} MCP server available?", "url": f"{BASE_URL}/mcp/server/{sl}/",
          "dateModified": day_, "about": {"@type": "SoftwareApplication", "name": name, "applicationCategory": "MCP server",
                                          **({"softwareVersion": v} if v else {}), "downloadUrl": purl},
          "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": BASE_URL}})


def pypi_page(name, sl, p, day_):
    v = str(p.get("version") or "")
    vv = ("" if v[:1] in "vV" or not v[:1].isdigit() else "v") + v[:40]
    pub, cr, n = p.get("latest_published") or "", p.get("created") or "", p.get("releases")
    since = f" ({fmt(n)} release{'s' if n != 1 else ''}" + (f" since {cr}" if cr else "") + ")" if n else ""
    ans = (f"Yes, the package is published — on {day_} {name} was listed on PyPI (name match), not in the official MCP Registry: "
           f"latest version {v or '?'}" + (f", published {pub}" if pub else "") + since + ". "
           "This is a package listing, not a test of a running server.")
    k = [("Listed on PyPI", "outcome on " + day_), (v[:30] or "–", "latest version"), (pub or "–", "latest release"),
         (fmt(n) if n else "–", "releases")]
    purl = "https://pypi.org/project/" + name + "/"
    facts = [f'<li>Package: <a href="{e(purl)}" rel="nofollow noopener">{e(trunc(name, 160))}</a> (PyPI)</li>']
    if v: facts.append(f"<li>Latest version: {e(v[:40])}" + (f", published {e(pub)}" if pub else "") + "</li>")
    if cr: facts.append(f"<li>First upload: {e(cr)}</li>")
    if p.get("requires_python"): facts.append(f"<li>Requires Python: {e(str(p['requires_python'])[:60])}</li>")
    if p.get("license"): facts.append(f"<li>License (as declared): {e(p['license'][:60])}</li>")
    facts.append(f"<li>Install (generic; follow the package's own README for configuration): <code>{e('pip install ' + name)}</code></li>")
    meta = []
    if p.get("summary"): meta.append(f"<li>Summary (from the package, not verified by us): {e(trunc(p['summary'], 200))}</li>")
    for key, lab in (("repository", "Repository"), ("source", "Source"), ("homepage", "Homepage")):
        u = (p.get("project_urls") or {}).get(key)
        if isinstance(u, str) and u.startswith(("https://", "http://")):
            meta.append(f'<li>{lab}: <a href="{e(u)}" rel="nofollow noopener">{e(trunc(u, 200))}</a></li>')
    CITE = f"Datacensus (agents.datacensus.org), “Is {name} MCP server available? (PyPI)”, {BASE_URL}/mcp/server/{sl}/, PyPI JSON API of {day_}."
    body = f"""<h1>Is {e(name)} MCP server available?</h1>
<p><b>{e(ans)}</b></p>
{kpis(k)}
<h2>Package</h2><ul class="facts">{''.join(facts)}</ul>
<h2>About this package</h2><ul class="facts">{''.join(meta)}</ul>
<p class="meta"><b>Note:</b> data from the PyPI JSON API on {e(day_)}; the PyPI listing, not a running server, was checked. The package was found because its name matches "mcp" or "modelcontextprotocol" (so it may not be an MCP server at all) and it is not in the official MCP Registry. We keep packages with a summary, a non-yanked latest release and either at least 2 releases or a release in the last 180 days. We do not install or run it, so we cannot say whether it works on your machine. See the <a href="/mcp/servers/">list of all servers</a>, <a href="/mcp/">MCP Registry statistics</a> and the <a href="/about/#methodology">methodology</a>.</p>
{cite_box(e(CITE))}"""
    page(f"/mcp/server/{sl}/", f"Is {name} MCP server available? (PyPI{', ' + vv if vv else ''})",
         trunc(f"{ans} Listed on PyPI (name match), not in the official MCP Registry.", 300), body, day_,
         {"@context": "https://schema.org", "@type": "WebPage", "name": f"Is {name} MCP server available?", "url": f"{BASE_URL}/mcp/server/{sl}/",
          "dateModified": day_, "about": {"@type": "SoftwareApplication", "name": name, "applicationCategory": "MCP server",
                                          **({"softwareVersion": v} if v else {}), "downloadUrl": purl},
          "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": BASE_URL}})
