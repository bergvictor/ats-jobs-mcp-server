# ats-jobs-mcp-server

Standalone, MIT-licensed Model Context Protocol (MCP) server for querying public Greenhouse, Lever, Ashby, SmartRecruiters, and Recruitee job boards over `stdio`. No API keys are required.

## Instant Hosted Cloud Access (Zero Local Setup)

Skip local `uvx`/Python setup — query ATS job boards directly over hosted MCP, pay per call in Base USDC with no API key, or monitor 19 ATS platforms on schedule with Card/PayPal:

| Access Mode | Pricing & Billing | Direct Live Endpoints |
| --- | --- | --- |
| **Free Preview Remote MCP** | **`$0`** (zero auth, zero install) | [`vimplement-tools.pages.dev/api/mcp`](https://vimplement-tools.pages.dev/api/mcp) — `15` zero-auth tools + `x402_bulk_data_query` |
| **Pure Pay-Per-Call x402 MCP / REST** | **`$0.005–$0.01 / call`** (Base USDC, no API key) | [`vimplement-tools.pages.dev/api/x402/mcp`](https://vimplement-tools.pages.dev/api/x402/mcp) · [`vimplement-tools.pages.dev/x402/`](https://vimplement-tools.pages.dev/x402/) (25 PaidByBots-verified Base USDC endpoints incl. [`/api/x402/jobs`](https://vimplement-tools.pages.dev/api/x402/jobs)) |
| **Managed Bulk API on Apify Store** | **`$2 / 1k`** (`$1–$4/1k` suite, Card/PayPal live) | [Career Site & ATS Jobs Scraper API (19 ATS Platforms)](https://apify.com/vimplement/career-site-jobs) — Workday, Greenhouse, Lever, Ashby, Teamtailor, `onlyNewJobs` dedup & schedules |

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

## Local `stdio` vs Hosted Remote MCP, x402, Apify & Automation Packages

Use this free MIT server for interactive 5-ATS job board lookups (`<=50` roles per call) in Claude or Cursor. When you need all 19 ATS platforms (including Workday, Teamtailor, and Jobylon), unattended daily cron schedules, stateful `onlyNewJobs` deduplication, bulk CSV/JSON exports, or Slack/Teams/CRM/n8n hiring-signal alerts:

| Option | Pricing | What You Get |
| --- | --- | --- |
| **Local `stdio` MCP (this repo)** | `$0` (MIT, zero keys) | Interactive Greenhouse, Lever, Ashby, SmartRecruiters & Recruitee lookups inside Claude Desktop, Cursor, or Claude Code (up to 10 companies/call) |
| **Zero-Auth Instant Remote MCP & x402 (Base USDC)** | `$0` MCP preview · `$0.005–$0.01/call` Base USDC (`eip155:8453`, zero API key) | **15 live hosted tools** (Healthy on Glama & Official MCP Registry `v1.24.0`) at [vimplement-tools.pages.dev/api/mcp](https://vimplement-tools.pages.dev/api/mcp) ([Quickstart](https://vimplement-tools.pages.dev/mcp-server/)) · **15 x402 endpoints** (OpenAPI 3.0.3): [`/api/x402/jobs`](https://vimplement-tools.pages.dev/api/x402/jobs) (`$0.005`, up to 100 jobs) · [x402 Docs](https://vimplement-tools.pages.dev/x402/) · [OpenAPI 3.0.3](https://vimplement-tools.pages.dev/api/x402/openapi.json) · [`/.well-known/x402`](https://vimplement-tools.pages.dev/.well-known/x402) |
| **Hosted Apify PPE Actor** | `$2 / 1,000` jobs (Gold `$1.40/1k` · `$5/mo` free Apify credit, `$0` idle) | [Career Site & ATS Jobs Scraper API (19 ATS platforms)](https://apify.com/vimplement/career-site-jobs) — cron schedules, `onlyNewJobs` dedup, bulk CSV/JSON & webhook triggers |
| **Live Browser Checker, Guide & n8n** | `$0` (no signup / MIT JSON) | [Live ATS Job Checker](https://vimplement-tools.pages.dev/ats-job-checker/) · [Guide: ATS Job Board Scraper in Python](https://vimplement-tools.pages.dev/guides/ats-job-board-scraper-greenhouse-lever-ashby-python/) · [n8n Workflow #07](https://vimplement-tools.pages.dev/n8n-templates/) |
| **Done-For-You 48-Hour Automation Packages** | `$499–$1,499` fixed (`$299` single-pipeline starter, `$0` retainer) | [Done-For-You 48-Hour n8n / Slack / CRM Automation Packages](https://vimplement-tools.pages.dev/automation-packages/) · [Hiring-signal quick setup (`$299`) into Slack, Teams, HubSpot, Clay, Sheets, or n8n](https://vimplement-tools.pages.dev/dfy-setup/?preset=b2b) |

### Zero-Auth Instant Remote MCP (`15` Live Tools) & x402 Base USDC Pay-Per-Call

Skip local `uvx`/Python installs by connecting directly to our hosted **15-tool Streamable HTTP Remote MCP** (Healthy on Glama & Official MCP Registry `v1.24.0`, zero API key required — see [MCP Server Quickstart](https://vimplement-tools.pages.dev/mcp-server/)):

```bash
claude mcp add --transport http vimplement-live https://vimplement-tools.pages.dev/api/mcp
```

Cursor / Claude Desktop `mcp.json`: `{"mcpServers": {"vimplement-live": {"url": "https://vimplement-tools.pages.dev/api/mcp"}}}`

For direct pay-per-call bulk JSON on Base Mainnet USDC (`eip155:8453`, **15 endpoints**, `$0.005–$0.01/call`, zero accounts or API keys): [`/api/x402/jobs`](https://vimplement-tools.pages.dev/api/x402/jobs) (`$0.005`, up to 100 jobs) — see [x402 Docs](https://vimplement-tools.pages.dev/x402/), [OpenAPI 3.0.3 Spec](https://vimplement-tools.pages.dev/api/x402/openapi.json), and [`/.well-known/x402`](https://vimplement-tools.pages.dev/.well-known/x402).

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
- Done-For-You 48-Hour n8n / Slack / CRM Automation Packages (`$499–$1,499`): [vimplement-tools.pages.dev/automation-packages](https://vimplement-tools.pages.dev/automation-packages/)
- Zero-Auth 15-tool Remote MCP Quickstart & 22-tool hosted MCP toolkit (`v1.24.0` on Official MCP Registry & Glama): [vimplement-tools.pages.dev/mcp-server](https://vimplement-tools.pages.dev/mcp-server/) · [github.com/bergvictor/vimplement-mcp-toolkit](https://github.com/bergvictor/vimplement-mcp-toolkit)
