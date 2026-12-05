"""Apify Actor + Local CLI entrypoint for Multi-ATS Hiring & Tech-Stack Diff Monitor."""

import argparse
import asyncio
import datetime as dt
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

from src.analyzer import diff_company_jobs
from src.fetchers import fetch_board, parse_target

ROOT = Path(__file__).resolve().parent.parent
LOCAL_DIR = ROOT / "local_storage"

DEFAULT_TARGETS: List[Dict[str, str]] = [
    {"ats": "greenhouse", "slug": "discord", "name": "Discord"},
    {"ats": "ashby", "slug": "linear", "name": "Linear"},
    {"ats": "lever", "slug": "turvo", "name": "Turvo"},
]


def filter_records(records: List[Dict[str, Any]], cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Apply user-configured keyword, tech-stack, quality-gate, and diff filters."""
    keywords = [k.strip().lower() for k in (cfg.get("keywords") or []) if str(k).strip()]
    stack_req = {s.strip().lower() for s in (cfg.get("stackFilter") or []) if str(s).strip()}
    only_changes = bool(cfg.get("onlyChanges", False))
    include_removed = bool(cfg.get("includeRemoved", True))
    excl_evergreen = bool(cfg.get("excludeEvergreen", False))
    excl_no_agency = bool(cfg.get("excludeNoAgency", False))
    excl_clearance = bool(cfg.get("excludeClearance", False))

    out = []
    for r in records:
        ctype = r.get("changeType", "NEW")
        if ctype == "REMOVED" and not include_removed:
            continue
        if only_changes and ctype not in ("NEW", "REPOSTED", "REMOVED"):
            continue
        if excl_evergreen and r.get("evergreen"):
            continue
        if excl_no_agency and r.get("noAgency"):
            continue
        if excl_clearance and r.get("clearanceRequired"):
            continue

        if keywords:
            hay = f"{r.get('title', '')} {r.get('department', '')} {r.get('descriptionSnippet', '')}".lower()
            if not any(kw in hay for kw in keywords):
                continue

        if stack_req:
            job_stack = {t.lower() for t in (r.get("techStack") or [])}
            if not (job_stack & stack_req):
                continue

        # Strip internal tracking keys before exporting clean dataset rows
        clean = {k: v for k, v in r.items() if k not in ("normKey", "contentHash", "firstGoneAt")}
        out.append(clean)
    return out


def resolve_targets(raw_targets: Any) -> Tuple[List[Dict[str, str]], int, bool]:
    """Normalize, parse, and deduplicate ATS targets; fall back to defaults if none valid."""
    if raw_targets is None:
        items: List[Any] = []
    elif isinstance(raw_targets, str):
        stripped = raw_targets.strip()
        if not stripped:
            items = []
        else:
            try:
                loaded = json.loads(stripped)
                if isinstance(loaded, list):
                    items = loaded
                elif isinstance(loaded, dict):
                    items = [loaded]
                else:
                    items = [loaded]
            except json.JSONDecodeError:
                items = [part.strip() for part in re.split(r"[\n,]+", stripped) if part.strip()]
    elif isinstance(raw_targets, dict):
        items = [raw_targets]
    elif isinstance(raw_targets, (list, tuple)):
        items = list(raw_targets)
    else:
        items = [raw_targets]

    parsed: List[Dict[str, str]] = []
    seen = set()
    skipped = 0
    for entry in items:
        t = parse_target(entry)
        if not t:
            skipped += 1
            continue
        ckey = (t["ats"], t["slug"].lower())
        if ckey not in seen:
            seen.add(ckey)
            parsed.append(t)

    if not parsed:
        defaults = [t for d in DEFAULT_TARGETS if (t := parse_target(d)) is not None]
        return defaults, skipped, True
    return parsed, skipped, False


def run_pipeline(
    cfg: Dict[str, Any], prev_state: Dict[str, Any], today: dt.date | None = None
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], List[Dict[str, Any]]]:
    """Execute board fetch + diff + filter synchronously; returns (dataset_rows, new_state, summaries)."""
    today = today or dt.date.today()
    parsed_targets, _, _ = resolve_targets(cfg.get("targets"))
    delay = float(cfg.get("requestDelaySec", 0.3))
    max_jobs = int(cfg.get("maxJobsPerCompany", 500))

    new_state = dict(prev_state or {})
    all_records: List[Dict[str, Any]] = []
    summaries: List[Dict[str, Any]] = []

    for t in parsed_targets:
        ckey = f"{t['ats']}:{t['slug']}"
        try:
            fetched = fetch_board(t["ats"], t["slug"])[:max_jobs]
            recs, updated_co_state, summary = diff_company_jobs(
                ckey, t["ats"], t["slug"], t["name"], fetched, new_state.get(ckey, {}), today
            )
            new_state[ckey] = updated_co_state
            all_records.extend(recs)
            summaries.append(summary)
        except Exception as exc:
            summaries.append({
                "company": t["name"],
                "ats": t["ats"],
                "slug": t["slug"],
                "error": f"{type(exc).__name__}: {exc}",
            })
        if delay > 0:
            time.sleep(delay)

    filtered = filter_records(all_records, cfg)
    return filtered, new_state, summaries


async def run_apify_actor() -> None:
    """Run inside Apify Cloud using official Apify SDK (safe under LIMITED_PERMISSIONS)."""
    from apify import Actor

    async with Actor:
        cfg = await Actor.get_input() or {}
        parsed_targets, skipped_targets, used_defaults = resolve_targets(cfg.get("targets"))
        if used_defaults and cfg.get("targets"):
            Actor.log.warning(
                f"No valid ATS targets found in input ({skipped_targets} invalid entries skipped); "
                "falling back to default demo boards: discord, linear, turvo."
            )
        elif skipped_targets > 0:
            Actor.log.warning(
                f"Skipped {skipped_targets} invalid target entries; running {len(parsed_targets)} valid ATS boards."
            )

        store_name = (cfg.get("stateStoreName") or "").strip()
        prev_state: Dict[str, Any] = {}
        named_store = None

        # Named Key-Value Stores require Full Permissions; fall back cleanly under LIMITED_PERMISSIONS
        if store_name:
            try:
                named_store = await Actor.open_key_value_store(name=store_name)
                prev_state = await named_store.get_value("SNAPSHOT_STATE") or {}
            except Exception as exc:
                Actor.log.info(
                    f"Named store '{store_name}' unavailable under current permissions ({type(exc).__name__}); "
                    "running clean snapshot mode."
                )
                named_store = None

        rows, next_state, summaries = run_pipeline(cfg, prev_state)

        if named_store is not None:
            try:
                await named_store.set_value("SNAPSHOT_STATE", next_state)
            except Exception as exc:
                Actor.log.warning(f"Could not save snapshot state: {exc}")

        await Actor.set_value("COMPANY_SUMMARIES", summaries)

        # Push dataset records in safe batches
        for i in range(0, len(rows), 100):
            await Actor.push_data(rows[i : i + 100])

        Actor.log.info(f"Completed cleanly: {len(summaries)} boards, {len(rows)} job records pushed.")


def run_local(input_path: Path) -> None:
    """Run 100% locally offline at ₹0 cost using local_storage/ JSON persistence."""
    cfg = json.loads(input_path.read_text(encoding="utf-8"))
    LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    state_file = LOCAL_DIR / "state.json"
    dataset_file = LOCAL_DIR / "dataset.json"
    summary_file = LOCAL_DIR / "summaries.json"

    prev_state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    rows, next_state, summaries = run_pipeline(cfg, prev_state)

    state_file.write_text(json.dumps(next_state, indent=2), encoding="utf-8")
    dataset_file.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    summary_file.write_text(json.dumps(summaries, indent=2), encoding="utf-8")

    print("=== MULTI-ATS DIFF RUN SUMMARY ===")
    for s in summaries:
        if "error" in s:
            print(f"  FAIL {s['ats']:10} {s['slug']:18} | {s['error']}")
        else:
            top = ", ".join(f"{k}:{v}" for k, v in list(s["topTechStack"].items())[:4])
            print(
                f"  OK   {s['ats']:10} {s['slug']:18} | live={s['liveJobs']:3} "
                f"new={s['newJobs']:3} repost={s['repostedJobs']} rem={s['removedJobs']} | {top}"
            )
    print(f"Exported {len(rows)} job records -> {dataset_file}")


def main() -> None:
    if os.environ.get("APIFY_IS_AT_HOME") == "1":
        asyncio.run(run_apify_actor())
        return

    ap = argparse.ArgumentParser(description="Multi-ATS Hiring & Tech-Stack Diff Monitor (Local)")
    ap.add_argument("--input", type=Path, default=ROOT / "sample_input.json")
    args = ap.parse_args()
    run_local(args.input)


if __name__ == "__main__":
    main()
