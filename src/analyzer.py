"""Deterministic tech-stack detection, quality gates, and snapshot diff engine."""

import datetime as dt
import hashlib
import html
import re
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

NO_AGENCY_RE = re.compile(
    r"(no\s+third[- ]?party\s+(agencies|recruiters|vendors|submissions)|"
    r"no\s+unsolicited\s+(resumes|candidates|agency|recruiter)|"
    r"do\s+not\s+accept\s+unsolicited\s+(resumes|agency|recruiter)|"
    r"does\s+not\s+accept\s+unsolicited\s+(resumes|agency|recruiter)|"
    r"not\s+accepting\s+agency\s+submissions|"
    r"strictly\s+no\s+agencies|no\s+recruitment\s+agencies|direct\s+applicants\s+only|"
    r"will\s+not\s+pay\s+a\s+fee\s+to\s+any\s+third[- ]?party)",
    re.I,
)

EVERGREEN_TITLE_RE = re.compile(
    r"\b(general\s+application|future\s+opportunities|talent\s+community|talent\s+pool|"
    r"don'?t\s+see\s+your\s+role|open\s+application|evergreen|expression\s+of\s+interest|"
    r"join\s+our\s+talent\s+network|speculative\s+application)\b",
    re.I,
)

EVERGREEN_BODY_RE = re.compile(
    r"(this\s+is\s+an\s+evergreen\s+(requisition|posting|role)|"
    r"continuously\s+accepting\s+applications\s+for\s+future\s+openings|"
    r"not\s+associated\s+with\s+a\s+specific\s+immediate\s+opening)",
    re.I,
)

CLEARANCE_RE = re.compile(
    r"\b(ts/sci|top\s+secret\s+clearance|active\s+secret\s+clearance|polygraph\s+required|"
    r"us\s+citizenship\s+is\s+required\s+due\s+to\s+itar|security\s+clearance\s+required)\b",
    re.I,
)

STACK_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("Python", re.compile(r"\bpython\b", re.I)),
    ("Go", re.compile(r"\b(golang|go\s+developer|go\s+engineer|go/rust|python/go|go,\s*python)\b", re.I)),
    ("Rust", re.compile(r"\brust\b", re.I)),
    ("TypeScript", re.compile(r"\btypescript\b", re.I)),
    ("Java", re.compile(r"\bjava\b(?!script)", re.I)),
    ("C++", re.compile(r"(?<!\w)c\+\+(?!\w)", re.I)),
    ("Scala", re.compile(r"\bscala\b", re.I)),
    ("React", re.compile(r"\breact(\.js)?\b", re.I)),
    ("Node.js", re.compile(r"\bnode(\.js|js)\b", re.I)),
    ("SQL", re.compile(r"\bsql\b", re.I)),
    ("PostgreSQL", re.compile(r"\b(postgres|postgresql)\b", re.I)),
    ("Spark", re.compile(r"\b(pyspark|apache\s+spark|\bspark\b)\b", re.I)),
    ("Kafka", re.compile(r"\bkafka\b", re.I)),
    ("Airflow", re.compile(r"\bairflow\b", re.I)),
    ("dbt", re.compile(r"\bdbt\b", re.I)),
    ("Snowflake", re.compile(r"\bsnowflake\b", re.I)),
    ("Databricks", re.compile(r"\bdatabricks\b", re.I)),
    ("BigQuery", re.compile(r"\bbigquery\b", re.I)),
    ("ClickHouse", re.compile(r"\bclickhouse\b", re.I)),
    ("Redis", re.compile(r"\bredis\b", re.I)),
    ("AWS", re.compile(r"\baws\b|amazon web services", re.I)),
    ("GCP", re.compile(r"\bgcp\b|google cloud", re.I)),
    ("Azure", re.compile(r"\bazure\b", re.I)),
    ("Kubernetes", re.compile(r"\b(kubernetes|k8s)\b", re.I)),
    ("Docker", re.compile(r"\bdocker\b", re.I)),
    ("Terraform", re.compile(r"\bterraform\b", re.I)),
    ("PyTorch", re.compile(r"\bpytorch\b", re.I)),
    ("LLM/GenAI", re.compile(r"\b(llm|llms|genai|generative ai|langchain|rag)\b", re.I)),
    ("MLOps", re.compile(r"\bmlops\b", re.I)),
    ("GraphQL", re.compile(r"\bgraphql\b", re.I)),
]


def strip_html(raw: Optional[str]) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def extract_stack(title: str, desc: str) -> List[str]:
    haystack = f"{title} {desc}"
    return [label for label, pat in STACK_PATTERNS if pat.search(haystack)][:10]


def compute_content_hash(desc: str) -> str:
    norm = re.sub(r"[^a-z0-9]+", " ", (desc or "").lower()).strip()
    core = norm[150:-150] if len(norm) > 400 else norm
    return hashlib.sha256(core.encode("utf-8")).hexdigest()[:16]


def parse_iso_date(ts: Optional[str]) -> Optional[dt.date]:
    if not ts:
        return None
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).date()
    except Exception:
        m = re.match(r"(\d{4}-\d{2}-\d{2})", str(ts))
        return dt.date.fromisoformat(m.group(1)) if m else None


def norm_text(val: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (val or "").lower()).strip()


def eval_gates(ats: str, job: Dict[str, Any]) -> Dict[str, bool]:
    """Run deterministic kill-switch checks on full JD text BEFORE truncation."""
    full_text = f"{job.get('title', '')}\n{job.get('desc', '')}"
    loc = job.get("location") or ""
    multi_hub = loc.count(";") >= 4 or loc.count(",") >= 5
    gh_prospect = ats == "greenhouse" and not job.get("internal_req_id")
    evergreen = bool(
        EVERGREEN_TITLE_RE.search(job.get("title", ""))
        or EVERGREEN_BODY_RE.search(job.get("desc", ""))
        or multi_hub
        or gh_prospect
    )
    return {
        "noAgency": bool(NO_AGENCY_RE.search(full_text)),
        "evergreen": evergreen,
        "clearanceRequired": bool(CLEARANCE_RE.search(full_text)),
    }


def diff_company_jobs(
    company_key: str,
    ats: str,
    slug: str,
    company_name: str,
    fetched_jobs: List[Dict[str, Any]],
    prev_company_state: Dict[str, Dict[str, Any]],
    today: dt.date,
) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]], Dict[str, Any]]:
    """Diff live board against previous snapshot with circuit-breaker & repost detection."""
    today_iso = today.isoformat()
    prev_active = [v for v in prev_company_state.values() if v.get("isActive", True)]

    # Circuit breaker: skip state wipeout if an active board suddenly returns empty/truncated
    if (len(prev_active) >= 3 and len(fetched_jobs) == 0) or (
        len(prev_active) >= 10 and len(fetched_jobs) < int(len(prev_active) * 0.25)
    ):
        return [], prev_company_state, {
            "circuitBreakerTripped": True,
            "prevActive": len(prev_active),
            "fetched": len(fetched_jobs),
        }

    next_state: Dict[str, Dict[str, Any]] = {}
    records: List[Dict[str, Any]] = []
    stack_counter: Counter = Counter()
    seen_uids = set()

    # Index inactive jobs from the last 30d for cloned-ID repost detection
    inactive_by_key: Dict[str, Dict[str, Any]] = {}
    for uid, old in prev_company_state.items():
        if not old.get("isActive", True):
            for k in (old.get("internalReqId"), old.get("normKey"), old.get("contentHash")):
                if k:
                    inactive_by_key[k] = old

    for j in fetched_jobs:
        ext_id = j.get("external_id", "")
        title = j.get("title", "")
        if not ext_id or not title:
            continue

        uid = f"{ats}:{slug}:{ext_id}"
        seen_uids.add(uid)
        norm_key = f"{company_key}|{norm_text(title)}|{norm_text(j.get('location', ''))}"
        stack = extract_stack(title, j.get("desc", ""))
        stack_counter.update(stack)
        chash = compute_content_hash(j.get("desc", ""))
        gates = eval_gates(ats, j)
        pub_date = parse_iso_date(j.get("published_at"))

        old = prev_company_state.get(uid)
        repost_count = 0
        change_type = "NEW"
        first_seen = today

        if old:
            first_seen = dt.date.fromisoformat(old["firstSeen"])
            repost_count = old.get("repostCount", 0)
            if old.get("isActive", True):
                change_type = "UNCHANGED"
            else:
                gone_ref = dt.date.fromisoformat(old.get("firstGoneAt") or old["lastSeen"])
                absent = (today - gone_ref).days
                if 2 <= absent <= 21:
                    repost_count += 1
                    change_type = "REPOSTED"
                elif absent > 30:
                    first_seen = today
                    change_type = "NEW"
                else:
                    change_type = "UNCHANGED"
        else:
            prior = (
                inactive_by_key.get(j.get("internal_req_id") or "")
                or inactive_by_key.get(norm_key)
                or inactive_by_key.get(chash)
            )
            if prior:
                gone_ref = dt.date.fromisoformat(prior.get("firstGoneAt") or prior["lastSeen"])
                absent = (today - gone_ref).days
                if 2 <= absent <= 21:
                    repost_count = prior.get("repostCount", 0) + 1
                    first_seen = dt.date.fromisoformat(prior["firstSeen"])
                    change_type = "REPOSTED"

        eff_start = min(pub_date, first_seen) if pub_date else first_seen
        days_open = max(0, (today - eff_start).days)

        rec = {
            "jobUid": uid,
            "company": company_name,
            "ats": ats,
            "slug": slug,
            "externalId": ext_id,
            "internalReqId": j.get("internal_req_id", ""),
            "title": title,
            "location": j.get("location", ""),
            "department": j.get("department", ""),
            "compensation": j.get("compensation", ""),
            "url": j.get("url", ""),
            "publishedAt": j.get("published_at"),
            "updatedAt": j.get("updated_at"),
            "firstSeen": first_seen.isoformat(),
            "lastSeen": today_iso,
            "daysOpen": days_open,
            "isActive": True,
            "changeType": change_type,
            "repostCount": repost_count,
            "techStack": stack,
            "noAgency": gates["noAgency"],
            "evergreen": gates["evergreen"],
            "clearanceRequired": gates["clearanceRequired"],
            "descriptionSnippet": (j.get("desc", "") or "")[:500],
            "normKey": norm_key,
            "contentHash": chash,
        }
        next_state[uid] = {**rec, "firstGoneAt": None}
        records.append(rec)

    # Carry forward & flag jobs that disappeared since previous snapshot
    for uid, old in prev_company_state.items():
        if uid in seen_uids:
            continue
        gone_at = old.get("firstGoneAt") or today_iso
        absent = (today - dt.date.fromisoformat(gone_at)).days
        if absent <= 30:
            was_active = old.get("isActive", True)
            updated_old = {
                **old,
                "isActive": False,
                "firstGoneAt": gone_at,
                "changeType": "REMOVED" if was_active else "INACTIVE",
            }
            next_state[uid] = updated_old
            if was_active:
                records.append(updated_old)

    summary = {
        "company": company_name,
        "ats": ats,
        "slug": slug,
        "liveJobs": len(seen_uids),
        "newJobs": sum(1 for r in records if r["changeType"] == "NEW"),
        "repostedJobs": sum(1 for r in records if r["changeType"] == "REPOSTED"),
        "removedJobs": sum(1 for r in records if r["changeType"] == "REMOVED"),
        "topTechStack": dict(stack_counter.most_common(10)),
        "circuitBreakerTripped": False,
    }
    return records, next_state, summary
