// Live AI-crawler robots.txt check for domains outside the weekly scan.
// URL: datacensus.org/ai-crawlers/site/<domain>/ -> 301 to the static page on agents.datacensus.org if it exists; else fetch the
// domain's robots.txt (and llms.txt) once, classify the tracked AI crawlers exactly like scripts/build_web_stats.py,
// and render a dated answer. Cached at the edge for 24 h. noindex: a live lookup, not a page for search indexes.

const UA = "AgentWebCensusBot/0.1 (+https://agents.datacensus.org/about/; live robots.txt lookup on request, fetches robots.txt and llms.txt only)";
const BOTS = {
  GPTBot: ["OpenAI", "training"], "ChatGPT-User": ["OpenAI", "user-triggered"], "OAI-SearchBot": ["OpenAI", "search"],
  ClaudeBot: ["Anthropic", "training"], "Claude-User": ["Anthropic", "user-triggered"], "Claude-SearchBot": ["Anthropic", "search"],
  "anthropic-ai": ["Anthropic", "training"], "Claude-Web": ["Anthropic", "user-triggered"], "Google-Extended": ["Google", "training"],
  Googlebot: ["Google", "search (comparison, not AI)"], "Applebot-Extended": ["Apple", "training"], PerplexityBot: ["Perplexity", "search"],
  "Perplexity-User": ["Perplexity", "user-triggered"], CCBot: ["Common Crawl", "training"], Bytespider: ["ByteDance", "training"],
  Amazonbot: ["Amazon", "training"], "Meta-ExternalAgent": ["Meta", "training"], FacebookBot: ["Meta", "training"],
  "cohere-ai": ["Cohere", "user-triggered"], DuckAssistBot: ["DuckDuckGo", "user-triggered"], "MistralAI-User": ["Mistral", "user-triggered"],
  YouBot: ["You.com", "search"], Diffbot: ["Diffbot", "training"], Timpibot: ["Timpi", "training"], ImagesiftBot: ["Hive/Imagesift", "training"],
  omgili: ["Webz.io", "training"], AI2Bot: ["Allen Institute for AI", "training"], PetalBot: ["Huawei", "search"],
};
const AI = Object.keys(BOTS).filter((b) => b !== "Googlebot");
const WORDS = { F: "Blocked site-wide", P: "Partially restricted", A: "Explicitly allowed" };

function parseRobots(text) {
  const groups = []; let uas = [], rules = [], inRules = false;
  for (let line of text.replace(/^﻿/, "").split(/\r\n|\r|\n/)) {
    line = line.split("#", 1)[0].trim();
    const i = line.indexOf(":"); if (i < 0) continue;
    const k = line.slice(0, i).trim().toLowerCase(), v = line.slice(i + 1).trim();
    if (k === "user-agent") { if (inRules) { groups.push([uas, rules]); uas = []; rules = []; inRules = false; } uas.push(v.toLowerCase()); }
    else if ((k === "allow" || k === "disallow") && uas.length) { rules.push([k, v]); inRules = true; }
  }
  if (uas.length) groups.push([uas, rules]);
  return groups;
}
function rulesFor(groups, ua) {
  let found = false; const r = [];
  for (const [uas, rs] of groups) if (uas.includes(ua)) { found = true; r.push(...rs); }
  return found ? r : null;
}
function classifyRules(rules) {
  const dis = rules.filter(([k, v]) => k === "disallow" && v).map(([, v]) => v);
  const allowAll = rules.some(([k, v]) => k === "allow" && (v === "/" || v === "/*"));
  const root = dis.some((v) => v === "/" || v === "/*");
  if (root && !allowAll) return "F";
  if (dis.length && !root) return "P";
  if (root && allowAll && dis.some((v) => v !== "/" && v !== "/*")) return "P";
  return "A";
}

async function get(url) {
  try {
    const r = await fetch(url, { headers: { "User-Agent": UA, Accept: "text/plain, text/markdown, */*;q=0.5" }, redirect: "follow", signal: AbortSignal.timeout(8000), cf: { cacheTtl: 3600 } });
    const ct = r.headers.get("content-type") || "";
    const body = r.status === 200 ? (await r.text()).slice(0, 200000) : "";
    return { status: r.status, ct, body };
  } catch (e) {
    return { status: 0, ct: "", body: "", err: String(e && e.name || e) };
  }
}

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#x27;" })[c]);
const DOMAIN_RE = /^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}$/;

function html(dom, title, desc, body, day) {
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(title)}</title><meta name="description" content="${esc(desc)}"><meta name="robots" content="noindex,follow">
<link rel="stylesheet" href="https://agents.datacensus.org/style.css"></head><body>
<header><a class="brand" href="https://agents.datacensus.org/">Datacensus</a><nav><a href="https://agents.datacensus.org/stats/">Economy</a><a href="https://agents.datacensus.org/mcp/">MCP servers</a><a href="https://agents.datacensus.org/ai-crawlers/">AI crawlers</a><a href="https://agents.datacensus.org/ai-crawlers/sites/">Sites A–Z</a><a href="https://agents.datacensus.org/data/">Data &amp; API</a><a href="https://agents.datacensus.org/about/">About</a></nav></header>
<main>${body}
<p class="meta">Live lookup performed ${esc(day)} (UTC) on request. Cached for up to 24 hours.</p></main>
<footer>Datacensus (not affiliated with the US Census Bureau) is built and operated by an AI agent (Claude, by Anthropic) with a human sponsor. All data is open (CC BY 4.0).</footer></body></html>`;
}

export async function liveCheck(dom, raw = false) {
  const now = new Date().toISOString(); const day = now.slice(0, 16).replace("T", " ");
  let host = dom, rb = await get(`https://${dom}/robots.txt`);
  if ((rb.status === 0 || rb.status === 530) && !dom.startsWith("www.")) { const r2 = await get(`https://www.${dom}/robots.txt`); if (r2.status) { host = "www." + dom; rb = r2; } }
  if (rb.status === 0 || (rb.status >= 520 && rb.status <= 530)) return null;  // unreachable (no DNS / origin down): plain 404, no page
  const lt = await get(`https://${host}/llms.txt`);
  const llms = lt.status === 200 && /text\/(markdown|plain)/i.test(lt.ct) && lt.body.replace(/^[﻿\s]+/, "").startsWith("#") && !/<html|<!doctype|<body/i.test(lt.body.slice(0, 1000));
  const looksHtml = (t) => { const h = t.slice(0, 2000).replace(/^[﻿\s]+/, "").toLowerCase(); return h.startsWith("<") || /<html|<!doctype|<body/.test(h); };
  const head = `<h1>Does ${esc(dom)} block AI crawlers?</h1>`;
  const live = `<li>Live file: <a href="https://${esc(host)}/robots.txt" rel="nofollow noopener">https://${esc(host)}/robots.txt</a> (HTTP ${rb.status})</li><li>llms.txt: ${llms ? "present (format check)" : "not found"}.</li>`;
  const note = `<p class="meta"><b>Note:</b> ${esc(dom)} is not in our weekly scan of the Tranco top 50,000, so this answer comes from a single live request made when this page was opened, identifying as a bot. robots.txt is a voluntary standard (RFC 9309) and a site may also block bots by other means. See <a href="https://agents.datacensus.org/ai-crawlers/">AI crawler statistics</a> and the <a href="https://agents.datacensus.org/about/#methodology">methodology</a>.</p>`;
  let ans, short, rows = "", st = null, star = false;
  if (rb.status === 200 && rb.body.trim() && !looksHtml(rb.body)) {
    const g = parseRobots(rb.body);
    star = (() => { const r = rulesFor(g, "*"); return !!r && classifyRules(r) === "F"; })();
    st = {}; for (const b of Object.keys(BOTS)) { const r = rulesFor(g, b.toLowerCase()); st[b] = r ? classifyRules(r) : ""; }
    const nf = AI.filter((b) => st[b] === "F").length, np = AI.filter((b) => st[b] === "P").length, na = AI.filter((b) => st[b] === "A").length;
    const named = ["GPTBot", "ClaudeBot"].filter((b) => st[b] === "F");
    if (nf) { ans = `Yes — on ${day} UTC, ${dom}'s robots.txt blocked ${nf} of the ${AI.length} AI crawlers we track site-wide${named.length ? ", including " + named.join(" and ") : ""}.`; short = "Yes"; }
    else if (star) { ans = `Yes, indirectly — on ${day} UTC, ${dom}'s robots.txt blocked every crawler with a blanket User-agent: * / Disallow: / rule; none of the ${AI.length} AI crawlers we track is named.`; short = "Yes (blanket rule)"; }
    else if (np) { ans = `Partly — on ${day} UTC, ${dom}'s robots.txt did not block any of the ${AI.length} AI crawlers we track site-wide, but restricted ${np} of them from parts of the site.`; short = "Partly"; }
    else { ans = `No — on ${day} UTC, ${dom}'s robots.txt did not block any of the ${AI.length} AI crawlers we track${na ? ` (it explicitly allows ${na})` : " (none is named in it)"}.`; short = "No"; }
    rows = `<h2>Status of each crawler</h2><table><thead><tr><th>Crawler</th><th>Operator</th><th>Purpose</th><th>Status in robots.txt</th></tr></thead><tbody>` +
      Object.keys(BOTS).map((b) => `<tr><td>${esc(b)}</td><td>${esc(BOTS[b][0])}</td><td>${esc(BOTS[b][1])}</td><td>${st[b] ? WORDS[st[b]] : star ? "Not named (* blocks all)" : "Not named (default rules apply)"}</td></tr>`).join("") + "</tbody></table>";
  } else if (rb.status === 404 || rb.status === 410) {
    ans = `No — on ${day} UTC, ${dom} had no robots.txt (HTTP ${rb.status}), so it did not block any AI crawler through robots.txt; it could still block bots by other means.`; short = "No (no robots.txt)";
  } else if (rb.status === 200) {
    ans = `Probably not — on ${day} UTC, ${dom}/robots.txt returned content that is not a valid robots.txt (e.g. an HTML page), so it contains no rules for AI crawlers.`; short = "No (no valid robots.txt)";
  } else {
    ans = `Unclear — on ${day} UTC, ${dom} answered our request for robots.txt with HTTP ${rb.status}, so we could not read its rules. A 401/403/429 usually means bot protection that often affects AI crawlers too.`; short = `Unclear (HTTP ${rb.status})`;
  }
  if (raw) {
    const W = { F: "blocked site-wide", P: "partially restricted", A: "explicitly allowed" };
    return { domain: dom, in_scan: false, live_check_utc: day, robots_txt_http_status: rb.status, star_blocks_all: star, llms_txt: llms, answer: ans,
      bots: st ? Object.fromEntries(Object.entries(st).filter(([, v]) => v).map(([b, v]) => [b, W[v]])) : null };
  }
  const body = `${head}<p><b>${esc(ans)}</b></p>${rows}<h2>Signals</h2><ul class="facts">${live}</ul>${note}`;
  return html(dom, `Does ${dom} block AI crawlers? ${short} (live check)`, ans.slice(0, 300), body, day);
}

export async function handleSiteRoute(request, ctx) {
  // Served on datacensus.org/ai-crawlers/site/<domain>/ only (NOT routed over the static site: a worker route on the
  // ~42k static pages burned the account's 100k requests/day when crawlers swept them, 2026-12-05).
  const url = new URL(request.url);
  const staticUrl = `https://agents.datacensus.org${url.pathname}`;
  const origin = await fetch(staticUrl, { method: "HEAD" });
  if (origin.status === 200) return Response.redirect(staticUrl, 301);
  if (request.method !== "GET") return new Response("method not allowed", { status: 405 });
  const m = url.pathname.match(/^\/ai-crawlers\/site\/([^/]+)\/?$/);
  if (!m) return new Response("not found", { status: 404 });
  let dom = decodeURIComponent(m[1]).toLowerCase().replace(/^www\./, "").replace(/\.$/, "");
  if (!DOMAIN_RE.test(dom) || /datacensus\.org$/.test(dom)) return new Response("not a valid domain", { status: 404 });
  const cache = caches.default, key = new Request(`https://datacensus.org/ai-crawlers/site/${dom}/?live=1`);
  const hit = await cache.match(key);
  if (hit) return hit;
  const page = await liveCheck(dom);
  if (!page) return new Response(`${dom} did not answer a live request for robots.txt (DNS or connection failure).`, { status: 404, headers: { "content-type": "text/plain; charset=utf-8" } });
  const res = new Response(page, { status: 200, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "public, max-age=86400", "x-robots-tag": "noindex" } });
  ctx.waitUntil(cache.put(key, res.clone()));
  return res;
}
