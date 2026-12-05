# Greenhouse, Lever & Ashby Jobs Scraper & Tech-Stack Diff

**Scrape structured job postings, extract 30+ tech-stack signals, filter ghost/no-agency jobs, and track real-time hiring diffs (`NEW`, `REPOSTED`, `REMOVED`) across Greenhouse, Lever, and Ashby — in seconds, with zero browsers or proxies.**

Built by **[Clearbrook Ops](https://clearbrookops.com/tools.html)** for **B2B GTM teams, recruiting agencies, RevOps workflows, VC talent trackers, and AI Agents (Apify MCP ready)**.

---

## Why Use This ATS Scraper Instead of Generic Job Boards?

- **Direct Public ATS JSON APIs (Fast & Zero Proxies):** Queries Greenhouse (`boards-api.greenhouse.io`), Lever (`api.lever.co`), and Ashby (`api.ashbyhq.com`) directly — `3` company boards (~60–100 jobs) complete in **~4 seconds** with zero CAPTCHAs or flaky HTML scraping.
- **30+ Tech-Stack Signals Extracted Automatically:** Detects `Python`, `Go`, `Rust`, `TypeScript`, `Java`, `C++`, `React`, `Node.js`, `SQL`, `PostgreSQL`, `Spark`, `Kafka`, `Airflow`, `dbt`, `Snowflake`, `Databricks`, `BigQuery`, `ClickHouse`, `Redis`, `AWS`, `GCP`, `Azure`, `Kubernetes`, `Docker`, `Terraform`, `PyTorch`, `LLM/GenAI`, `MLOps`, and `GraphQL` — plus a per-company `COMPANY_SUMMARIES` tech-stack tally in Key-Value Store.
- **Deterministic Recruiting & Ghost-Job Gates:**
  - `evergreen`: Flags "General Application", talent pools, and multi-hub evergreen postings.
  - `noAgency`: Scans full job descriptions (including Lever `lists` & `additionalPlain`) for *"no third-party recruiters/agencies"* clauses.
  - `clearanceRequired`: Flags ITAR / TS-SCI / Top Secret clearance roles.
- **Stateful Hiring Diffs (`NEW` / `REPOSTED` / `REMOVED` / `UNCHANGED`):** Schedule weekly or daily runs with a named Key-Value Store to detect newly opened roles, disappeared roles, and cloned-ID reposts (protected by an empty-board circuit breaker).
- **Zero-Config Demo Fallback:** Calling the Actor with empty `{}` input automatically runs against `Discord` (Greenhouse), `Linear` (Ashby), and `Turvo` (Lever).

---

## Input Example

```json
{
  "targets": [
    "greenhouse:discord",
    "ashby:linear",
    "lever:turvo"
  ],
  "keywords": [],
  "stackFilter": ["Python", "LLM/GenAI"],
  "excludeEvergreen": true,
  "excludeNoAgency": false,
  "excludeClearance": false,
  "onlyChanges": false,
  "includeRemoved": true
}
```

> **Tip:** Pass shorthand strings (`"greenhouse:discord"`, `"ashby:linear"`, `"lever:turvo"`), full career board URLs (`"https://boards.greenhouse.io/discord"`, `"https://jobs.lever.co/turvo"`, `"https://jobs.ashbyhq.com/linear"`), or `{ "ats", "slug", "name" }` objects via API.

---

## Sample Output (JSON)

```json
{
  "jobUid": "ashby:linear:9f41c8e2-...",
  "company": "Linear",
  "ats": "ashby",
  "slug": "linear",
  "externalId": "9f41c8e2-...",
  "title": "Senior Product Engineer",
  "location": "Remote (US / Europe)",
  "department": "Engineering",
  "compensation": "$180K – $220K",
  "url": "https://jobs.ashbyhq.com/linear/9f41c8e2-...",
  "publishedAt": "2026-11-18T14:20:00Z",
  "firstSeen": "2026-11-26",
  "lastSeen": "2026-11-26",
  "daysOpen": 8,
  "isActive": true,
  "changeType": "NEW",
  "repostCount": 0,
  "techStack": ["TypeScript", "React", "GraphQL", "PostgreSQL"],
  "noAgency": false,
  "evergreen": false,
  "clearanceRequired": false,
  "descriptionSnippet": "We are looking for a Senior Product Engineer to build fast, keyboard-first workflows..."
}
```

---

## Output Fields Reference

| Field | Type | Description |
| :--- | :--- | :--- |
| `company` | `string` | Company display name |
| `ats` | `string` | Source ATS (`greenhouse`, `lever`, or `ashby`) |
| `changeType` | `string` | `NEW`, `REPOSTED`, `UNCHANGED`, or `REMOVED` |
| `title` | `string` | Official job title |
| `location` | `string` | Job location / remote region |
| `department` | `string` | Department or team name |
| `compensation` | `string` | Salary range when exposed by Ashby / Lever |
| `daysOpen` | `number` | Days open since earliest `publishedAt` / `firstSeen` |
| `techStack` | `string[]` | Extracted technical stack tags (up to 10 per job) |
| `evergreen` | `boolean` | `true` if general application / ghost / multi-hub evergreen |
| `noAgency` | `boolean` | `true` if JD explicitly forbids third-party recruiters |
| `clearanceRequired` | `boolean` | `true` if security clearance / ITAR is required |
| `url` | `string` | Direct public job posting URL |

---

## Quickstart Integrations (MCP, n8n, Python & cURL)

### 1. Apify MCP Server (Claude Desktop / Cursor)
Add this Actor directly as a live tool in your AI assistant:

```json
{
  "mcpServers": {
    "apify-ats": {
      "url": "https://mcp.apify.com/?tools=clearbrookops/greenhouse-lever-ashby-jobs-scraper-tech-stack-diff"
    }
  }
}
```

### 2. Free n8n Workflow Starter Kit
Import our 4-node **Weekly Hiring & Tech-Stack Slack Alert** template (zero community plugins required):
- Repo: [`github.com/clearbrookops/apify-b2b-signal-starters`](https://github.com/clearbrookops/apify-b2b-signal-starters) (`1-ats-hiring-stack-alerts/n8n-workflow.json`)

### 3. Direct cURL / Webhook Call
```bash
curl -X POST "https://api.apify.com/v2/acts/clearbrookops~greenhouse-lever-ashby-jobs-scraper-tech-stack-diff/run-sync-get-dataset-items" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"targets":["ashby:linear","greenhouse:discord"],"stackFilter":["TypeScript","Python"],"onlyChanges":true}'
```

### 4. Python (`apify-client`)
```python
from apify_client import ApifyClient

client = ApifyClient("YOUR_APIFY_TOKEN")
run = client.actor("clearbrookops/greenhouse-lever-ashby-jobs-scraper-tech-stack-diff").call(
    run_input={"targets": ["ashby:linear", "greenhouse:discord"], "excludeEvergreen": True}
)
items = list(client.dataset(run["defaultDatasetId"]).iterate_items())
```

---

## Transparent Pricing & Cost Examples

Simple **Pay-Per-Event** pricing (no monthly subscription, no proxy surcharges):
- **Actor start:** `$0.00005` per run
- **Job listing result:** `$1.50` per `1,000` jobs (`$0.0015` per job record)

| Typical Use Case | Records | Estimated Cost |
| :--- | :---: | :---: |
| Test run on 3 sample boards (`Discord`, `Linear`, `Turvo`) | ~100 jobs | **~$0.15** |
| Weekly GTM alert across 10 target accounts (`onlyChanges: true`) | ~25 new jobs/wk | **~$0.15/mo** |
| Full recruiting agency market scan (50 startup boards) | 1,000 jobs | **~$1.50** |

---

## FAQ

- **Do I need proxies or Apify browser credits?** No. This Actor fetches public JSON endpoints directly at 128–512 MB RAM.
- **How do I find a company's ATS slug?** Open their careers page (`boards.greenhouse.io/<slug>`, `jobs.lever.co/<slug>`, or `jobs.ashbyhq.com/<slug>`) and pass `ats:slug`.
- **Support & Custom Integrations:** [`clearbrookops.com/support.html`](https://clearbrookops.com/support.html) · `harsh@clearbrookops.com`
