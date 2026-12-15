"""Per-domain pages: /ai-crawlers/site/<domain>/ (all scanned ranked domains with a readable robots.txt) and /ai-crawlers/sites/ index."""
import datetime as dt, json, os, re
from sitelib import *

TOP_N = 10**9  # all scanned domains with a readable robots.txt
WORDS = {"F": "Blocked site-wide", "P": "Partially restricted", "A": "Explicitly allowed", "*": "Blocked via blanket * rule"}
NOT_NAMED = "Not named (default rules apply)"

def _w(c):
    return WORDS.get(c, "Not named")

def _sentence(b, o, n):
    if n == "F" and o != "F": return f"started blocking {b} site-wide (previously: {_w(o).lower()})"
    if o == "F" and n != "F": return f"stopped blocking {b} site-wide (now: {_w(n).lower()})"
    return f"changed its rule for {b} from “{_w(o).lower()}” to “{_w(n).lower()}”"

def change_lines(date, bots, l, dom=None):
    """Plain-English list items for one change event."""
    out = []
    for b, (o, n) in sorted((bots or {}).items(), key=lambda kv: (kv[0] in ("Googlebot",), kv[0])):
        out.append(f"On {date}{' ' + dom if dom else ''} {_sentence(b, o, n)}.")
    if l:
        out.append(f"On {date}{' ' + dom if dom else ''} " + ("added a valid llms.txt." if l[1] else "no longer serves a valid llms.txt."))
    return out

def changes_section(d, gen, prev_scan):
    """HTML 'Changes' section for a per-site page."""
    fs = d.get("fs")
    items = []
    ch = d.get("ch")
    if ch:
        items += change_lines(gen, ch.get("bots"), ch.get("l"))
    for ev in reversed(d.get("hist", [])):
        items += change_lines(ev[0], ev[1], ev[2] if len(ev) > 2 else None)
    if ch:
        lead = f"<p>Compared with the previous scan on {e(ch.get('since', prev_scan))}, {e(d['d'])} changed its AI-crawler rules:</p>"
    elif prev_scan and fs and fs < gen:
        lead = f"<p>No change in AI-crawler rules (robots.txt rules for the crawlers we track, llms.txt) since the previous scan on {e(prev_scan)}.</p>"
    else:
        lead = ""
    ul = "<ul class=\"facts\">" + "".join(f"<li>{e(t)}</li>" for t in items) + "</ul>" if items else ""
    older = ""
    if not ch and items:
        lead += "<p>Earlier changes we recorded:</p>"
    first = f"<p class=\"meta\">First scanned on {e(fs)}. The scan is repeated weekly; <a href=\"/ai-crawlers/changes/\">see all sites that changed this week</a>.</p>" if fs else ""
    if not (lead or ul or first):
        return ""
    return f"<h2>Changes</h2>{lead}{ul}{older}{first}"

def build(W, domains, upd, day):
    gen = W["generated"]; mon = dt.date.fromisoformat(gen).strftime("%b %Y")
    cat = W["bots_catalog"]
    ai = [b for b in cat if not cat[b].get("comparison_only")]
    N = W["domains_scanned"]  # headline scope (top 10,000)
    NL = W.get("lookup_domains_scanned", N)  # all scanned domains (per-site lookup, top 50,000)
    sel = [d for d in domains["domains"] if d["r"] <= TOP_N and d["rb"] == "ok"]
    cnt = lambda d, c: sum(1 for b in ai if d["b"].get(b) == c)
    joinl = lambda xs: xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]
    scope = f"Tranco list {W.get('tranco_list_id','')}"
    for i, d in enumerate(sel):
        dom, bm = d["d"], d["b"]
        nf, nstar, np_, na = cnt(d, "F"), cnt(d, "*"), cnt(d, "P"), cnt(d, "A")
        named_f = [b for b in ("GPTBot", "ClaudeBot") if bm.get(b) == "F"]
        if nf:
            ans = f"Yes: as of {gen}, {dom}'s robots.txt blocks {nf} of the {len(ai)} AI crawlers we track site-wide" + (f", including {joinl(named_f)}" if named_f else "") + "."
            short = "Yes"
        elif d["s"]:
            ans = f"Yes, indirectly: as of {gen}, {dom}'s robots.txt blocks every crawler, including AI crawlers, with a blanket User-agent: * / Disallow: / rule; none of the {len(ai)} AI crawlers we track is named."
            short = "Yes (blanket rule)"
        elif np_:
            ans = f"Partly: as of {gen}, {dom}'s robots.txt does not block any of the {len(ai)} AI crawlers we track site-wide, but restricts {np_} of them from parts of the site."
            short = "Partly"
        else:
            ans = f"No: as of {gen}, {dom}'s robots.txt does not block any of the {len(ai)} AI crawlers we track" + (f" (it explicitly allows {na})." if na else " (none is named in it).")
            short = "No"
        if nf and d["s"]:
            ans += " It also has a blanket rule blocking all other crawlers."
        rows, unnamed = [], []
        for b in cat:
            c = bm.get(b)
            if c is None: unnamed.append(b); continue  # compact: only crawlers named in robots.txt get a row
            rows.append([b, cat[b]["operator"], cat[b]["purpose"] + (" (comparison, not AI)" if b not in ai else ""), WORDS.get(c, NOT_NAMED)])
        cs = d.get("cs")
        cs_txt = ", ".join(f"{k}={v}" for k, v in sorted(cs.items())) if cs else "none found"
        llms = "present (format check)" if d["l"] else "not found"
        x = d.get("x")
        exc = (f"<h2>Relevant robots.txt lines</h2><pre>{e(x)}</pre><p class=\"meta\">Only groups naming a tracked AI crawler, at most 40 lines, from the scan of {gen}.</p>" if x
               else "<h2>Relevant robots.txt lines</h2><p>No group in this robots.txt names an AI crawler we track.</p>")
        prev = sel[i - 1] if i else None; nxt = sel[i + 1] if i + 1 < len(sel) else None
        nav = " · ".join(x_ for x_ in [f'<a href="/ai-crawlers/site/{e(prev["d"])}/">← #{prev["r"]} {e(prev["d"])}</a>' if prev else "",
                                       f'<a href="/ai-crawlers/site/{e(nxt["d"])}/">#{nxt["r"]} {e(nxt["d"])} →</a>' if nxt else "",
                                       '<a href="/ai-crawlers/sites/">all sites</a>', '<a href="/ai-crawlers/">AI crawler statistics</a>'] if x_)
        CITE = f"Datacensus (agents.datacensus.org), “Does {dom} block AI crawlers?”, {BASE_URL}/ai-crawlers/site/{dom}/, robots.txt scan of {gen} ({scope})."
        body = f"""<h1>Does {e(dom)} block AI crawlers? GPTBot, ClaudeBot status ({mon})</h1>
<p><b>{e(ans)}</b></p>
{kpis([(f"#{d['r']}", "Tranco rank"), (nf, f"of {len(ai)} AI crawlers blocked site-wide"), (np_ + na, "partially restricted or explicitly allowed"), ("yes" if d["l"] else "no", "llms.txt present (format check)")])}
<h2>Status of each crawler</h2>{table(['Crawler','Operator','Purpose','Status in robots.txt'], rows) if rows else ''}
<p>{"Not named" if rows else "None of the tracked crawlers is named"}{(' (the <code>User-agent: *</code> rules apply' + (', which block the whole site' if d['s'] else '') + '): ' + e(', '.join(unnamed)) + '.') if unnamed else '.'}</p>
<h2>Other signals</h2><ul class="facts"><li>llms.txt: {llms}.</li><li>Content-Signal directive (Cloudflare): {e(cs_txt)}.</li><li>Blanket block of all bots (<code>User-agent: *</code> / <code>Disallow: /</code>): {'yes' if d['s'] else 'no'}.</li><li>AI crawlers named in robots.txt: {d['n']} of {len(ai)}.</li>
<li>Live file: <a href="https://{e(dom)}/robots.txt" rel="nofollow noopener">https://{e(dom)}/robots.txt</a></li></ul>
{exc}
{changes_section(d, gen, domains.get("previous_scan"))}
<p class="meta"><b>Note:</b> robots.txt is a voluntary standard (RFC 9309); it does not technically stop any crawler, and a site may also block bots by other means. The file may have changed since the scan on {gen}; check the live file above. See the <a href="/about/#methodology">methodology</a> for how statuses are derived.</p>
{cite_box(e(CITE))}
<p>{nav}</p>"""
        verdict = short.split(" (")[0]
        stat = lambda b: WORDS.get(bm.get(b), "not named").lower()
        if d["s"] and not nf:
            desc = f"Yes: {dom} blocks all crawlers, including all {len(ai)} AI crawlers, with a blanket User-agent: * rule in robots.txt. Scan of {gen}."
        else:
            desc = f"{verdict}: {dom} blocks {nf} of {len(ai)} AI crawlers in robots.txt. GPTBot: {stat('GPTBot')}. ClaudeBot: {stat('ClaudeBot')}. Scan of {gen}."
        ttl = (f"Does {dom} block AI bots? All crawlers blocked ({mon})" if d["s"] and not nf else f"Does {dom} block GPTBot & ClaudeBot? ({mon})")
        page(f"/ai-crawlers/site/{dom}/", ttl, meta_desc(desc), body, gen)

    n_unread = build_unreadable(domains, gen, mon, ai, scope)
    code = lambda d, b: {"F": "blocked", "P": "partial", "A": "allowed", "*": "blocked (* rule)"}.get(d["b"].get(b), "not named")
    INDEX_N = 5000
    idx = [d for d in sel if d["r"] <= INDEX_N]
    compact = {d["d"]: [d["r"], cnt(d, "F"), d["b"].get("GPTBot") or "", d["b"].get("ClaudeBot") or ""] for d in sel}
    os.makedirs(f"{OUT}/data", exist_ok=True)
    json.dump({"generated": gen, "scope": scope, "fields": ["rank", "ai_bots_blocked_by_name", "GPTBot_code", "ClaudeBot_code"],
               "codes": {"F": "blocked site-wide", "P": "partial", "A": "explicitly allowed", "*": "not named, blocked via * rule", "": "not named"},
               "domains": compact}, open(f"{OUT}/data/ai-crawlers-sites.json", "w"), separators=(",", ":"))
    trs = "".join(f'<tr><td class="n">{d["r"]}</td><td><a href="/ai-crawlers/site/{e(d["d"])}/">{e(d["d"])}</a></td><td class="n">{cnt(d, "F")}</td>'
                  f'<td>{code(d, "GPTBot")}</td><td>{code(d, "ClaudeBot")}</td><td>{"yes" if d["l"] else "no"}</td></tr>' for d in idx)
    js = """<script>var g=document.getElementById('go');if(g){g.onsubmit=function(ev){ev.preventDefault();var v=document.getElementById('gd').value.toLowerCase().trim().replace(/^https?:\\/\\//,'').replace(/^www\\./,'').split('/')[0];if(v)location.href='https://datacensus.org/ai-crawlers/site/'+encodeURIComponent(v)+'/'}}var q=document.getElementById('q');if(q){q.oninput=function(){var v=q.value.toLowerCase().trim();document.querySelectorAll('#t tbody tr').forEach(function(r){r.style.display=r.cells[1].textContent.indexOf(v)<0?'none':''})}}</script>"""
    body = f"""<h1>Which top websites block AI crawlers? ({mon})</h1>
<p>robots.txt policies of the top {fmt(len(idx))} ranked websites ({e(scope)}) that serve a readable robots.txt, scan of {gen}. Click a domain for the full per-crawler answer. Domains whose robots.txt could not be read are not listed.</p>
<p>Every other scanned site (the top {fmt(NL)} of the Tranco list, {fmt(len(sel))} with a readable robots.txt in total) has its own page at <code>/ai-crawlers/site/&lt;domain&gt;/</code>; any other domain gets a live robots.txt check at <code>https://datacensus.org/ai-crawlers/site/&lt;domain&gt;/</code>. Jump straight to one:</p>
<form id="go"><label>Go to domain: <input id="gd" type="text" placeholder="e.g. example.com" autocomplete="off"></label> <button type="submit">Open</button></form>
<p>All {fmt(len(sel))} sites as compact data: <a href="/data/ai-crawlers-sites.json">/data/ai-crawlers-sites.json</a> (domain → rank, AI bots blocked, GPTBot code, ClaudeBot code).</p>
<p><label>Filter the table below by domain: <input id="q" type="search" placeholder="e.g. nytimes" autocomplete="off"></label></p>
<table id="t"><thead><tr><th class="n">Rank</th><th>Domain</th><th class="n">AI bots blocked</th><th>GPTBot</th><th>ClaudeBot</th><th>llms.txt</th></tr></thead><tbody>{trs}</tbody></table>{js}
<p class="meta">“AI bots blocked” = number of the {len(ai)} AI crawlers we track that are blocked site-wide by name. “blocked (* rule)” = not named, but a blanket <code>User-agent: *</code> rule blocks everything. robots.txt is voluntary and may have changed since the scan.</p>
{cite_box(e(f'Datacensus (agents.datacensus.org), “Which top websites block AI crawlers?”, {BASE_URL}/ai-crawlers/sites/, scan of {gen}.'))}
<p><a href="/ai-crawlers/">← AI crawler statistics</a></p>"""
    page("/ai-crawlers/sites/", f"Which top websites block AI crawlers? Top {fmt(len(idx))} sites, searchable ({mon})",
         f"Searchable list of the {fmt(len(idx))} most popular websites with a robots.txt and whether each blocks GPTBot, ClaudeBot and other AI crawlers (scan of {gen}).", body, gen)

    C = W.get("changes_since_previous_scan")
    if C:
        build_changes_page(W, domains, C, gen, mon, ai, scope)
    return len(sel) + n_unread

UNREAD = {  # robots.txt status -> (short answer, explanation)
    "notfound": ("No (no robots.txt)", "No: as of {gen}, {dom} has no robots.txt (the file returned “not found”), so it does not block any AI crawler through robots.txt. Under RFC 9309 a missing robots.txt means crawlers may access the whole site; the site could still block bots by other means (firewall, CDN bot management, terms of service)."),
    "invalid": ("No (no valid robots.txt)", "Probably not: as of {gen}, {dom}/robots.txt returned content that is not a valid robots.txt (typically an HTML page), so it contains no rules blocking AI crawlers; crawlers generally treat this like a missing robots.txt. The site could still block bots by other means (firewall, CDN bot management)."),
    "403": ("Unclear (bots refused, HTTP 403)", "Unclear: as of {gen}, {dom} refused our crawler's request for robots.txt with HTTP 403 (Forbidden). That usually means a firewall or CDN bot protection blocks automated clients, which often affects AI crawlers too. Under RFC 9309 an unavailable robots.txt (4xx) itself imposes no rules, so we cannot tell which AI crawlers it names."),
    "401": ("Unclear (HTTP 401)", "Unclear: as of {gen}, {dom} answered our request for robots.txt with HTTP 401 (authentication required), so we could not read its rules. Automated clients appear to be challenged; under RFC 9309 an unavailable robots.txt (4xx) imposes no rules."),
    "429": ("Unclear (rate-limited)", "Unclear: as of {gen}, {dom} rate-limited our request for robots.txt (HTTP 429), so we could not read its rules. Sites that rate-limit unknown bots often limit AI crawlers as well."),
}

def build_unreadable(domains, gen, mon, ai, scope):
    """Short dated pages for scanned domains whose robots.txt could not be read: the status itself answers the question."""
    n = 0
    for d in domains["domains"]:
        rb = d.get("rb")
        if rb not in UNREAD: continue
        dom = d["d"]; short, tmpl = UNREAD[rb]
        ans = tmpl.format(gen=gen, dom=dom)
        CITE = f"Datacensus (agents.datacensus.org), “Does {dom} block AI crawlers?”, {BASE_URL}/ai-crawlers/site/{dom}/, robots.txt scan of {gen} ({scope})."
        body = f"""<h1>Does {e(dom)} block AI crawlers? robots.txt status ({mon})</h1>
<p><b>{e(ans)}</b></p>
{kpis([(f"#{d['r']}", "Tranco rank"), (short, "robots.txt result on " + gen), ("yes" if d.get("l") else "no", "llms.txt present (format check)")])}
<ul class="facts"><li>robots.txt request result: {e(rb if rb not in ("notfound", "invalid") else {"notfound": "not found (404/410)", "invalid": "HTTP 200 but not a robots.txt"}[rb])}.</li>
<li>AI crawlers tracked: {len(ai)} (GPTBot, ClaudeBot, Google-Extended, CCBot, PerplexityBot, …). See <a href="/ai-crawlers/">AI crawler statistics</a>.</li>
<li>Live file: <a href="https://{e(dom)}/robots.txt" rel="nofollow noopener">https://{e(dom)}/robots.txt</a> (it may have changed since {gen}).</li></ul>
<p class="meta">One request for robots.txt per weekly scan from GitHub Actions, identifying as a bot. A different client (a browser, or a crawler the site allow-lists) can get a different answer. robots.txt is voluntary (RFC 9309). <a href="/ai-crawlers/sites/">All sites</a> · <a href="/about/#methodology">methodology</a>.</p>
{cite_box(e(CITE))}"""
        page(f"/ai-crawlers/site/{dom}/", f"Does {dom} block GPTBot & ClaudeBot? ({mon})", meta_desc(ans), body, gen)
        n += 1
    return n

def build_changes_page(W, domains, C, gen, mon, ai, scope):
    prev = C["previous_scan"]
    ch = [d for d in domains["domains"] if d.get("ch")][:500]
    N = C["domains_compared"]
    def cnt_rows(m):
        return [[f'<a href="/ai-crawlers/{re.sub("[^a-z0-9]+", "-", b.lower()).strip("-")}/">{e(b)}</a>', n] for b, n in m.items()]
    blk = cnt_rows(C["newly_blocking"]); unb = cnt_rows(C["newly_unblocked"])
    items = []
    for d in ch:
        lines = change_lines(gen, d["ch"].get("bots"), d["ch"].get("l"))
        items.append(f'<tr><td class="n">{d["r"]}</td><td><a href="/ai-crawlers/site/{e(d["d"])}/">{e(d["d"])}</a></td><td>' + "<br>".join(e((lambda t: t[:1].upper() + t[1:])(x.replace(f"On {gen} ", ""))) for x in lines) + "</td></tr>")
    facts = [f"Between the scans of {prev} and {gen}, {fmt(C['domains_changed'])} of {fmt(N)} top sites (readable robots.txt in both scans, top {fmt(W.get('headline_scope_top_n', N))}) changed their rules for at least one tracked crawler or their llms.txt.",
             f"{fmt(C['llms_txt_added'])} sites added a valid llms.txt and {fmt(C['llms_txt_removed'])} dropped theirs in that period (same top-{fmt(W.get('headline_scope_top_n', N))} scope)."]
    body = f"""<h1>Which websites changed their AI crawler rules this week?</h1>
<p class="meta">Comparison of two weekly robots.txt scans ({e(scope)}): {prev} and {gen}. Counts cover the top {fmt(W.get('headline_scope_top_n', N))} sites; the list below shows the {fmt(len(ch))} highest-ranked changed sites from the full scan.</p>
<ul class="facts">{''.join(f'<li>{e(f)}</li>' for f in facts)}</ul>
<h2>Sites that started blocking a crawler, by crawler</h2>{table(['Crawler','Sites newly blocking it site-wide'], blk, (1,)) if blk else '<p>None.</p>'}
<h2>Sites that stopped blocking a crawler, by crawler</h2>{table(['Crawler','Sites no longer blocking it site-wide'], unb, (1,)) if unb else '<p>None.</p>'}
<h2>Changed sites (top {fmt(len(ch))} by rank)</h2><table><thead><tr><th class="n">Rank</th><th>Domain</th><th>What changed</th></tr></thead><tbody>{"".join(items)}</tbody></table>
<p class="meta">“Blocking” = a robots.txt group naming the crawler has <code>Disallow: /</code> (site-wide). A change can also be a site editing its robots.txt for other reasons. robots.txt is voluntary; see the <a href="/about/#methodology">methodology</a>. Sites that were unreadable in either scan are not compared.</p>
{cite_box(e(f'Datacensus (agents.datacensus.org), “Which websites changed their AI crawler rules this week?”, {BASE_URL}/ai-crawlers/changes/, scans of {prev} and {gen}.'))}
<p><a href="/ai-crawlers/">← AI crawler statistics</a></p>"""
    page("/ai-crawlers/changes/", f"Which websites changed their AI crawler rules this week? ({mon})",
         f"{fmt(C['domains_changed'])} of {fmt(N)} top sites changed their robots.txt rules for AI crawlers or their llms.txt between the scans of {prev} and {gen}; list of the highest-ranked changes.", body, gen)
