# ats-jobs-mcp-server

Standalone, MIT-licensed Model Context Protocol (MCP) server for querying public Greenhouse, Lever, Ashby, SmartRecruiters, and Recruitee job boards over `stdio`. No API keys are required.

## Tools

| Tool | Parameters | Defaults | Purpose |
| --- | --- | --- | --- |
| `list_company_jobs` | `company_slug`, `ats`, `query`, `location`, `remote_only`, `limit` | required, `"auto"`, `""`, `""`, `False`, `20` | List and filter open roles for a single company board |
| `search_multi_company_jobs` | `companies`, `query`, `location`, `remote_only`, `limit_per_company` | required, `""`, `""`, `False`, `10` | Query up to 10 companies concurrently (`"slug"` or `"ats:slug"`) |
| `detect_company_ats` | `company_slug` | required | Probe all five ATS platforms and return matching open-role counts and board URLs |
| `get_hiring_summary` | `company_slug`, `ats` | required, `"auto"` | Aggregate open-role counts by department, top locations, and remote vs onsite share |

All four tools are read-only, return compact JSON, and clamp `limit` and `limit_per_company` to `1..50`.

### Public Endpoints

| ATS | Endpoint | Notes |
| --- | --- | --- |
| `greenhouse` | `boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=false` | Lowercased slug; fetches `/departments` only when inline departments are omitted |
| `lever` | `api.lever.co/v0/postings/{slug}?mode=json` | Lowercased slug |
| `ashby` | `api.ashbyhq.com/posting-api/job-board/{slug}` | Lowercased slug; excludes entries where `isListed` is `false` |
| `smartrecruiters` | `api.smartrecruiters.com/v1/companies/{slug}/postings` | Case-sensitive slug (for example `BoschGroup`); reads the first 100 postings and reports `total_jobs` alongside `fetched_jobs` or `analyzed_jobs` |
| `recruitee` | `{slug}.recruitee.com/api/offers/` | Lowercased DNS-label slug; excludes non-published offers |

When `ats="auto"`, all five endpoints are queried concurrently and the first non-empty match in order (`greenhouse`, `lever`, `ashby`, `smartrecruiters`, `recruitee`) is returned. Each normalized job record contains `id`, `title`, `location`, `department`, `employment_type`, `remote`, `posted_at`, `url`, and `ats`.

## Local `stdio` vs Hosted Cloud (Apify PPE) vs `$299` Turnkey Setup

Use this free MIT server for interactive 5-ATS job board lookups (`<=50` roles per call) in Claude or Cursor. When you need all 19 ATS platforms (including Workday, Teamtailor, and Jobylon), unattended daily cron schedules, stateful `onlyNewJobs` deduplication, bulk CSV/JSON exports, or Slack/Teams/CRM/n8n hiring-signal alerts:

| Option | Pricing | What You Get |
| --- | --- | --- |
| **Local `stdio` MCP (this repo)** | `$0` (MIT, zero keys) | Interactive Greenhouse, Lever, Ashby, SmartRecruiters & Recruitee lookups inside Claude Desktop, Cursor, or Claude Code (up to 10 companies/call) |
| **Zero-Install Remote MCP & x402 (Base USDC)** | `$0` MCP preview · `$0.005/call` Base USDC (`eip155:8453`, zero API key) | Streamable HTTP MCP at [vimplement-tools.pages.dev/api/mcp](https://vimplement-tools.pages.dev/api/mcp) · Pay-per-call bulk JSON: [`/api/x402/jobs`](https://vimplement-tools.pages.dev/api/x402/jobs) (`$0.005`, up to 100 jobs) · [x402 Docs](https://vimplement-tools.pages.dev/x402/) · [`/.well-known/x402`](https://vimplement-tools.pages.dev/.well-known/x402) |
| **Hosted Apify PPE Actor** | `$2 / 1,000` jobs (`$5/mo` free Apify credit, `$0` idle) | [Career Site & ATS Jobs Scraper API (19 ATS platforms)](https://apify.com/vimplement/career-site-jobs) — cron schedules, `onlyNewJobs` dedup, bulk CSV/JSON & webhook triggers |
| **Live Browser Checker, Guide & n8n** | `$0` (no signup / MIT JSON) | [Live ATS Job Checker](https://vimplement-tools.pages.dev/ats-job-checker/) · [Guide: ATS Job Board Scraper in Python](https://vimplement-tools.pages.dev/guides/ats-job-board-scraper-greenhouse-lever-ashby-python/) · [n8n Workflow #07](https://vimplement-tools.pages.dev/n8n-templates/) |
| **Done-For-You 48h Async Setup** | `$299` flat (`$0` retainer) | [Wire daily target-account hiring alerts into Slack, Teams, HubSpot, Clay, Sheets, or n8n in 48h](https://vimplement-tools.pages.dev/dfy-setup/?preset=b2b) |

### Zero-Install Remote MCP & x402 Base USDC Pay-Per-Call

Skip local `uvx`/Python installs by connecting directly to the hosted Streamable HTTP MCP server (zero API key required):

```bash
claude mcp add --transport http vimplement-live https://vimplement-tools.pages.dev/api/mcp
```

Cursor / Claude Desktop `mcp.json`: `{"mcpServers": {"vimplement-live": {"url": "https://vimplement-tools.pages.dev/api/mcp"}}}`

For direct pay-per-call bulk JSON on Base Mainnet USDC (`eip155:8453`, zero accounts or API keys): [`/api/x402/jobs`](https://vimplement-tools.pages.dev/api/x402/jobs) (`$0.005`, up to 100 jobs) — see [x402 Docs](https://vimplement-tools.pages.dev/x402/) and [`/.well-known/x402`](https://vimplement-tools.pages.dev/.well-known/x402).

## Installation

Run directly with `uvx`:

```bash
uvx --from git+https://github.com/bergvictor/ats-jobs-mcp-server ats-jobs-mcp
```

Or install with `pip` inside a virtual environment (Python 3.10+):

```bash
python -m venv .venv
.venv/bin/pip install git+https://github.com/bergvictor/ats-jobs-mcp-server.git
```

Or run with Docker:

```bash
docker run -i --rm ghcr.io/bergvictor/ats-jobs-mcp-server:0.1.0
```

## Client Configuration

### Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "ats-jobs-mcp": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/bergvictor/ats-jobs-mcp-server", "ats-jobs-mcp"]
    }
  }
}
```

### Cursor

Add the same `mcpServers` entry to `.cursor/mcp.json` (project) or `~/.cursor/mcp.json` (global):

```json
{
  "mcpServers": {
    "ats-jobs-mcp": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/bergvictor/ats-jobs-mcp-server", "ats-jobs-mcp"]
    }
  }
}
```

### Claude Code

```bash
claude mcp add ats-jobs-mcp -- uvx --from git+https://github.com/bergvictor/ats-jobs-mcp-server ats-jobs-mcp
```

## Development

```bash
git clone https://github.com/bergvictor/ats-jobs-mcp-server.git
cd ats-jobs-mcp-server
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -v
```

## License

[MIT](LICENSE)

## Related Tools & Guides

- Guide — Connecting Claude Code & Cursor to live public data APIs via MCP: [vimplement-tools.pages.dev/guides/claude-code-mcp-data-apis](https://vimplement-tools.pages.dev/guides/claude-code-mcp-data-apis/)
- Full 22-tool hosted MCP toolkit: [github.com/bergvictor/vimplement-mcp-toolkit](https://github.com/bergvictor/vimplement-mcp-toolkit)
