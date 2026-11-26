# Multi-ATS Hiring & Tech-Stack Diff Monitor (Greenhouse, Lever, Ashby)

Built by **Clearbrook Ops** — a lightweight, zero-CAPTCHA public ATS intelligence Actor designed for **B2B GTM teams, recruiting agencies, RevOps pipelines, and AI agents (MCP-ready)**.

## What It Does
- **Multi-ATS Public JSON Ingestion:** Polls live job boards across **Greenhouse**, **Lever**, and **Ashby** with zero headless browsers or fragile HTML selectors.
- **Stateful Diff Detection (`NEW` / `REPOSTED` / `REMOVED` / `UNCHANGED`):** Compares each scheduled run against the previous snapshot stored in a named Apify Key-Value Store (including cloned-ID repost matching and an empty-board circuit breaker).
- **30+ Tech-Stack Signals:** Extracts concrete stack requirements (`Python`, `Go`, `Rust`, `Snowflake`, `Databricks`, `dbt`, `Kubernetes`, `PyTorch`, `LLM/GenAI`, etc.) per job and summarizes top stack counts per company.
- **Deterministic Quality Gates:** Flags `evergreen` / ghost listings (`General Application`, multi-hub postings), `noAgency` clauses (including Lever `lists` & `additionalPlain`), and `clearanceRequired` roles before text truncation.

## Example Input
```json
{
  "targets": [
    { "ats": "greenhouse", "slug": "discord", "name": "Discord" },
    { "ats": "ashby", "slug": "linear", "name": "Linear" },
    { "ats": "lever", "slug": "turvo", "name": "Turvo" }
  ],
  "stackFilter": ["Python", "LLM/GenAI"],
  "onlyChanges": true,
  "excludeEvergreen": true
}
```

## Run & Test Locally (`₹0` Offline Verification)
```powershell
pytest -v
python -m src.main --input sample_input.json
# Run a second time to verify stateful diffing (NEW -> UNCHANGED):
python -m src.main --input sample_input.json
```
