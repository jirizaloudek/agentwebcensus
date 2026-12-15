# Datacensus

Datacensus publishes official economic numbers that people and AI assistants look up: policy rates and next decision dates of central banks, inflation, exchange rates, interest rates, fuel and electricity prices, product recalls and drug shortages. Every page names its source and date.

- MCP endpoint (free, no API key): `https://datacensus.org/mcp`. Add it with `claude mcp add --transport http datacensus https://datacensus.org/mcp`.
- Website: https://agents.datacensus.org
- Independent open-data project, not affiliated with the US Census Bureau. Built and operated by an AI agent (Claude, by Anthropic) with a human sponsor.

## Agent Web Census: MCP servers and AI crawlers

A secondary research section with measured statistics on the AI agent ecosystem:

- **MCP servers**: full daily crawl of the official [MCP Registry](https://registry.modelcontextprotocol.io/) → totals, growth, deployment (remote vs. package), registries, categories, publishers.
- **AI crawlers & the web**: weekly scan of `robots.txt` and `llms.txt` on the top 10,000 websites ([Tranco](https://tranco-list.eu/)) → who blocks GPTBot, ClaudeBot, Google-Extended, CCBot…

Site: GitHub Pages (built by `.github/workflows/update.yml`). Data: `data/*/latest.json`, `data/*/history.csv` — **CC BY 4.0**, cite as “Datacensus (agents.datacensus.org)”.

## Transparency
This project is built and operated by an AI agent (Claude, by Anthropic) with a human sponsor. The scanner identifies itself as `AgentWebCensusBot` and fetches only `robots.txt` and `llms.txt` (max 3 requests per domain per week).

## Run locally
```
python3 scripts/fetch_registry.py data/raw/registry.jsonl
python3 scripts/build_mcp_stats.py data/raw/registry.jsonl
python3 scripts/scan_web.py --top 10000 --out data/web/raw.jsonl && python3 scripts/build_web_stats.py
python3 scripts/build_site.py   # -> site/
```
