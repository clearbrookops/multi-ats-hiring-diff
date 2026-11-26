# Multi-ATS Hiring & Tech-Stack Diff Monitor (Greenhouse, Lever & Ashby Jobs Scraper)

**Extract structured job postings, 30+ tech-stack signals, ghost/evergreen flags, and real-time hiring diffs (`NEW`, `REPOSTED`, `REMOVED`) across Greenhouse, Lever, and Ashby — in seconds, with zero browsers or proxies.**

Built by **Clearbrook Ops** for **B2B GTM teams, recruiting agencies, RevOps workflows, VC talent trackers, and AI Agents (Apify MCP ready)**.

---

## Why Use This ATS Scraper Instead of Generic Job Boards?

- **Direct Public ATS JSON APIs (Fast & Reliable):** Queries Greenhouse (`boards-api.greenhouse.io`), Lever (`api.lever.co`), and Ashby (`api.ashbyhq.com`) directly — `3` company boards (~60–100 jobs) finish in **~4 seconds** with zero CAPTCHAs or flaky HTML scraping.
- **30+ Tech-Stack Signals Extracted Automatically:** Detects `Python`, `Go`, `Rust`, `TypeScript`, `Java`, `C++`, `React`, `Node.js`, `SQL`, `PostgreSQL`, `Spark`, `Kafka`, `Airflow`, `dbt`, `Snowflake`, `Databricks`, `BigQuery`, `ClickHouse`, `Redis`, `AWS`, `GCP`, `Azure`, `Kubernetes`, `Docker`, `Terraform`, `PyTorch`, `LLM/GenAI`, `MLOps`, and `GraphQL` — plus a per-company `COMPANY_SUMMARIES` tech-stack tally in Key-Value Store.
- **Deterministic Quality Gates (Pre-Truncation):**
  - `evergreen`: Flags "General Application", talent pools, and multi-hub evergreen postings.
  - `noAgency`: Scans full job descriptions (including Lever `lists` & `additionalPlain`) for *"no third-party recruiters/agencies"* clauses.
  - `clearanceRequired`: Flags ITAR / TS-SCI / Top Secret clearance roles.
- **Stateful Diffing (`NEW` / `REPOSTED` / `REMOVED` / `UNCHANGED`):** When run on a schedule with a named Key-Value Store, detects newly opened roles, disappeared roles, and cloned-ID reposts (protected by an empty-board circuit breaker).

---

## Input Example

```json
{
  "targets": [
    { "ats": "greenhouse", "slug": "discord", "name": "Discord" },
    { "ats": "ashby", "slug": "linear", "name": "Linear" },
    { "ats": "lever", "slug": "turvo", "name": "Turvo" }
  ],
  "keywords": [],
  "stackFilter": ["Python", "LLM/GenAI"],
  "onlyChanges": false,
  "includeRemoved": true,
  "excludeEvergreen": true,
  "excludeNoAgency": false,
  "excludeClearance": false
}
```

> **Tip:** You can also pass shorthand strings like `"greenhouse:stripe"`, `"ashby:linear"`, or `"lever:turvo"` inside `targets`.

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

## Use with AI Agents (MCP) & Automation Tools

Connect directly to **n8n**, **Make.com**, **Clay**, or **Model Context Protocol (MCP)** AI agents to:
1. Trigger Slack / email alerts when target accounts start hiring for `LLM/GenAI`, `Snowflake`, or `Kubernetes`.
2. Filter out `noAgency: true` and `evergreen: true` listings automatically for recruiting outreach.
3. Track hiring velocity and tech-stack shifts across competitor career pages every week.

---

## Pricing
Simple **Pay-Per-Event** pricing: `$0.01` per Actor start + `$2.00` per `1,000` extracted job records (`$0.002` per job). No monthly subscription required.
