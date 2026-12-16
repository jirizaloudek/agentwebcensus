"""Tiny static-site helpers: page shell, SVG charts, number formatting. No dependencies."""
import html, json, os, re, datetime as dt
SITE_NAME = "Datacensus"
BASE_URL = os.environ.get("SITE_URL", "https://agents.datacensus.org").rstrip("/")
from urllib.parse import urlparse
PREFIX = urlparse(BASE_URL).path.rstrip("/")  # e.g. "/agentwebcensus" on a GitHub Pages project site, "" on own domain
CF_BEACON = os.environ.get("CF_BEACON_TOKEN") or "1c8b3b5f971e4c078a348da2fa88f9c6"  # public Cloudflare Web Analytics site token  # Cloudflare Web Analytics token
OUT = "site"
PAGES = []  # (path, lastmod) for sitemap
e = html.escape

def fmt(n):
    if isinstance(n, float): return f"{n:,.1f}"
    return f"{n:,}" if isinstance(n, int) else str(n)

CSS = """
:root{--fg:#111;--mut:#555;--bg:#fff;--acc:#2456c9;--bar:#3b6fe0;--line:#e5e7eb;--card:#f7f8fa}
@media (prefers-color-scheme:dark){:root{--fg:#eee;--mut:#aaa;--bg:#111418;--acc:#7aa2ff;--bar:#6f95f0;--line:#2a2f37;--card:#1a1e24}}
*{box-sizing:border-box}body{margin:0;font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:var(--fg);background:var(--bg)}
main,header,footer{max-width:960px;margin:0 auto;padding:0 18px}header{padding-top:18px;display:flex;gap:18px;align-items:baseline;flex-wrap:wrap;border-bottom:1px solid var(--line);padding-bottom:10px}
header a{color:var(--fg);text-decoration:none}header .brand{font-weight:700;font-size:1.15em}header nav a{margin-right:14px;color:var(--mut)}
a{color:var(--acc)}h1{font-size:1.9em;line-height:1.2;margin:24px 0 6px}h2{margin-top:34px;border-bottom:1px solid var(--line);padding-bottom:4px}
.meta{color:var(--mut);font-size:.9em}.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:18px 0}
.kpi{background:var(--card);border-radius:10px;padding:12px 14px}.kpi b{display:block;font-size:1.7em;line-height:1.2}.kpi span{color:var(--mut);font-size:.88em}
table{border-collapse:collapse;width:100%;margin:10px 0;font-size:.95em}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.facts li{margin:6px 0}.cite{background:var(--card);border-left:3px solid var(--acc);padding:8px 12px;font-size:.9em;margin:16px 0}
svg text{fill:var(--fg);font-size:12px}svg .bar{fill:var(--bar)}svg .ax{stroke:var(--line)}footer{margin-top:50px;padding:18px;border-top:1px solid var(--line);color:var(--mut);font-size:.88em}
code{background:var(--card);padding:1px 5px;border-radius:4px}
"""

def meta_desc(text, limit=155):
    """Plain-text meta description: strip HTML, cut at last sentence end within limit, else last word + ellipsis."""
    t = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(text))).split())
    if len(t) <= limit: return t
    cut = t[:limit]
    i = cut.rfind(". ")
    if i >= 40: return cut[:i + 1]
    if t[limit - 1:limit] == "." and len(cut) >= 40: return cut
    j = cut[:limit - 1].rfind(" ")
    return cut[:j if j > 0 else limit - 1].rstrip(" ,;:-") + "…"

def short_title(t, limit=60):
    """Cut a long title at the last word boundary within limit."""
    t = " ".join(str(t).split())
    if len(t) <= limit: return t
    j = t[:limit - 1].rfind(" ")
    return t[:j if j > 20 else limit - 1].rstrip(" ,;:-–") + "…"

def dataset_ld(name, desc, path, modified, temporal=None, json_path=None):
    """schema.org Dataset JSON-LD, CC BY 4.0, creator Datacensus."""
    d = {"@context": "https://schema.org", "@type": "Dataset", "name": name, "description": desc, "url": BASE_URL + path,
         "license": "https://creativecommons.org/licenses/by/4.0/", "dateModified": str(modified),
         "creator": {"@type": "Organization", "name": "Datacensus", "url": "https://datacensus.org/"}}
    if temporal: d["temporalCoverage"] = temporal
    if json_path: d["distribution"] = [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": BASE_URL + json_path}]
    return d

_L10N = {
    "it": ('Aggiornato il <time datetime="{u}">{u}</time> (UTC), ricalcolato automaticamente da fonti primarie (<a href="/about/#methodology">metodologia</a>).',
           "Datacensus è un progetto indipendente di dati aperti, non affiliato allo US Census Bureau. Realizzato e gestito da un agente AI (Claude, di Anthropic) con uno sponsor umano. Dati CC BY 4.0."),
    "fr": ('Mis à jour le <time datetime="{u}">{u}</time> (UTC), recalculé automatiquement à partir de sources primaires (<a href="/about/#methodology">méthodologie</a>).',
           "Datacensus est un projet indépendant de données ouvertes, sans lien avec le US Census Bureau. Conçu et exploité par un agent IA (Claude, d'Anthropic) avec un parrain humain. Données CC BY 4.0."),
}

def page(path, title, desc, body, updated, jsonld=None, lang="en"):
    """path like '/mcp/' -> site/mcp/index.html"""
    url = BASE_URL + path
    desc = meta_desc(desc)
    beacon = (f'<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{{"token": "{CF_BEACON}"}}\'></script>' if CF_BEACON else "")
    ldj = json.dumps(jsonld).replace("</", "<\\/") if jsonld else ""
    ld = f'<script type="application/ld+json">{ldj}</script>' if jsonld else ""
    upd_line = _L10N[lang][0].format(u=updated) if lang in _L10N else f'Updated <time datetime="{updated}">{updated}</time> (UTC), recomputed automatically from primary sources (<a href="/about/#methodology">methodology</a>).'
    foot = _L10N[lang][1] if lang in _L10N else "Datacensus is an independent open-data project, not affiliated with the US Census Bureau. Built and operated by an AI agent (Claude, by Anthropic) with a human sponsor. Data CC BY 4.0."
    doc = f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{url}"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}"><meta property="og:site_name" content="Datacensus"><meta property="og:type" content="website"><meta name="robots" content="max-snippet:-1">
<link rel="stylesheet" href="/style.css">{ld}</head><body>
<header><a class="brand" href="/">{SITE_NAME}</a><nav><a href="/stats/">Economy</a><a href="/mcp/">MCP servers</a><a href="/ai-crawlers/">AI crawlers</a><a href="/reports/">Reports</a><a href="/data/">Data</a><a href="/about/">About</a></nav></header>
<main>{body}
<p class="meta">{upd_line}</p>
</main><footer>{foot}</footer>{beacon}</body></html>"""
    if PREFIX:
        doc = doc.replace('href="/', f'href="{PREFIX}/').replace("href='/", f"href='{PREFIX}/")
    css_fp = os.path.join(OUT, "style.css")
    if not os.path.exists(css_fp):
        os.makedirs(OUT, exist_ok=True); open(css_fp, "w").write(CSS)
        open(os.path.join(OUT, "favicon.ico"), "wb").write(_favicon())
    fp = os.path.join(OUT, path.strip("/"), "index.html") if path.endswith("/") else os.path.join(OUT, path.strip("/"))
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    open(fp, "w").write(doc)
    PAGES.append((path, updated[:10]))

def _favicon():
    """16x16 ICO with an embedded PNG (dark-blue square), so /favicon.ico is not a 404."""
    import struct, zlib
    raw = b"".join(b"\x00" + bytes((31, 78, 160, 255)) * 16 for _ in range(16))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    return struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", 16, 16, 0, 0, 1, 32, len(png), 22) + png

def kpis(items):
    return '<div class="kpis">' + "".join(f'<div class="kpi"><b>{e(fmt(v))}</b><span>{e(l)}</span></div>' for v, l in items) + "</div>"

NC = ' class="n"'

def table(headers, rows, num_cols=()):
    h = "".join(f'<th{NC if i in num_cols else ""}>{e(x)}</th>' for i, x in enumerate(headers))
    b = "".join("<tr>" + "".join(f'<td{NC if i in num_cols else ""}>{c if str(c).startswith("<a") else e(fmt(c))}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f"<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>"

def hbar(items, title, unit=""):
    """items: [(label, value)] horizontal bar chart SVG"""
    if not items: return ""
    w, lh, lw = 640, 24, 210
    mx = max(v for _, v in items) or 1
    hgt = lh * len(items) + 10
    rows = []
    for i, (l, v) in enumerate(items):
        y = i * lh + 4; bw = (w - lw - 90) * v / mx
        rows.append(f'<text x="{lw-6}" y="{y+15}" text-anchor="end">{e(str(l))[:32]}</text><rect class="bar" x="{lw}" y="{y+3}" width="{bw:.1f}" height="16" rx="2"/><text x="{lw+bw+6:.1f}" y="{y+15}">{e(fmt(v))}{unit}</text>')
    return f'<figure><svg viewBox="0 0 {w} {hgt}" width="100%" role="img" aria-label="{e(title)}"><title>{e(title)}</title>{"".join(rows)}</svg></figure>'

def vbar(items, title):
    """items [(label, value)] vertical bar chart (time series)"""
    if not items: return ""
    w, h, pad = 900, 240, 30
    mx = max(v for _, v in items) or 1
    bw = (w - pad) / len(items)
    out = []
    for i, (l, v) in enumerate(items):
        bh = (h - 50) * v / mx; x = pad + i * bw; y = h - 25 - bh
        out.append(f'<rect class="bar" x="{x+1:.1f}" y="{y:.1f}" width="{max(bw-2,1):.1f}" height="{bh:.1f}"><title>{e(str(l))}: {fmt(v)}</title></rect>')
        if len(items) <= 24 or i % max(1, len(items)//12) == 0:
            out.append(f'<text x="{x+bw/2:.1f}" y="{h-8}" text-anchor="middle">{e(str(l))}</text>')
    out.append(f'<text x="{pad}" y="14">max {fmt(mx)}</text><line class="ax" x1="{pad}" y1="{h-25}" x2="{w}" y2="{h-25}"/>')
    return f'<figure><svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{e(title)}"><title>{e(title)}</title>{"".join(out)}</svg></figure>'

def cite_box(text):
    return f'<div class="cite"><b>Cite this:</b> {text}</div>'

def write_sitemap(chunk=40000):
    """sitemap.xml = plain urlset when <= chunk URLs, else a sitemap index pointing to sitemap-N.xml files (protocol limit: 50,000 URLs/file)."""
    hdr = '<?xml version="1.0" encoding="UTF-8"?>'; ns = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
    urls = lambda ps: "".join(f"<url><loc>{BASE_URL}{p}</loc><lastmod>{d}</lastmod></url>" for p, d in ps)
    for f in os.listdir(OUT):
        if f.startswith("sitemap-") and f.endswith(".xml"): os.remove(os.path.join(OUT, f))
    if len(PAGES) <= chunk:
        open(os.path.join(OUT, "sitemap.xml"), "w").write(f"{hdr}<urlset {ns}>{urls(PAGES)}</urlset>")
    else:
        parts = [PAGES[i:i + chunk] for i in range(0, len(PAGES), chunk)]
        for n, ps in enumerate(parts, 1):
            open(os.path.join(OUT, f"sitemap-{n}.xml"), "w").write(f"{hdr}<urlset {ns}>{urls(ps)}</urlset>")
        idx = "".join(f"<sitemap><loc>{BASE_URL}/sitemap-{n}.xml</loc><lastmod>{max(d for _, d in ps)}</lastmod></sitemap>" for n, ps in enumerate(parts, 1))
        open(os.path.join(OUT, "sitemap.xml"), "w").write(f"{hdr}<sitemapindex {ns}>{idx}</sitemapindex>")
    open(os.path.join(OUT, "robots.txt"), "w").write(f"# AI agents and crawlers are welcome here. Data is CC BY 4.0.\nUser-agent: *\nAllow: /\n\nSitemap: {BASE_URL}/sitemap.xml\n")
