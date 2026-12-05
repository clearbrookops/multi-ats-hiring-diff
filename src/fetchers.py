"""Public JSON ATS board fetchers for Greenhouse, Lever, and Ashby (zero auth/CAPTCHA)."""

import datetime as dt
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
import requests
from src.analyzer import strip_html

HEADERS = {
    "User-Agent": "ClearbrookOps-ATSDiff/1.0 (+https://clearbrookops.com)",
    "Accept": "application/json",
}


def _get_json_retry(url: str, timeout: int = 30, retries: int = 2) -> Any:
    last_exc: Optional[Exception] = None
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_exc = exc
            if attempt < retries - 1:
                time.sleep(1.2)
    raise last_exc  # type: ignore[misc]


def parse_target(entry: Any) -> Optional[Dict[str, str]]:
    """Accept 'ats:slug', full Greenhouse/Lever/Ashby URL, or {'ats', 'slug', 'name'} dict."""
    if isinstance(entry, str):
        raw = entry.strip()
        if not raw:
            return None
        if raw.startswith(("http://", "https://")):
            parsed = urlparse(raw)
            host = parsed.netloc.lower().split(":", 1)[0]
            segs = [s for s in parsed.path.split("/") if s]
            ats = ""
            slug = ""
            if host in ("boards.greenhouse.io", "job-boards.greenhouse.io") and segs:
                ats, slug = "greenhouse", segs[0]
            elif host == "boards-api.greenhouse.io" and len(segs) >= 3 and segs[0] == "v1" and segs[1] == "boards":
                ats, slug = "greenhouse", segs[2]
            elif host == "jobs.lever.co" and segs:
                ats, slug = "lever", segs[0]
            elif host == "api.lever.co" and len(segs) >= 3 and segs[0] == "v0" and segs[1] == "postings":
                ats, slug = "lever", segs[2]
            elif host == "jobs.ashbyhq.com" and segs:
                ats, slug = "ashby", segs[0]
            elif host == "api.ashbyhq.com" and len(segs) >= 3 and segs[0] == "posting-api" and segs[1] == "job-board":
                ats, slug = "ashby", segs[2]
            else:
                return None
            name = slug.replace("-", " ").title()
        else:
            parts = raw.split(":", 1)
            if len(parts) != 2:
                return None
            ats, slug = parts[0].strip().lower(), parts[1].strip()
            name = slug.replace("-", " ").title()
    elif isinstance(entry, dict):
        raw_ats = entry.get("ats")
        raw_slug = entry.get("slug")
        raw_name = entry.get("name")
        if not isinstance(raw_ats, str) or not isinstance(raw_slug, str):
            return None
        ats = raw_ats.strip().lower()
        slug = raw_slug.strip()
        name = (raw_name if isinstance(raw_name, str) and raw_name.strip() else slug.replace("-", " ").title()).strip()
    else:
        return None

    if ats not in ("greenhouse", "lever", "ashby") or not slug:
        return None
    return {"ats": ats, "slug": slug, "name": name}


def fetch_greenhouse(slug: str, timeout: int = 30) -> List[Dict[str, Any]]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
    data = _get_json_retry(url, timeout=timeout)
    out = []
    for j in data.get("jobs", []):
        ext_id = str(j.get("id", ""))
        depts = [d.get("name", "") for d in (j.get("departments") or []) if d.get("name")]
        out.append({
            "external_id": ext_id,
            "internal_req_id": str(j.get("internal_job_id") or ""),
            "title": (j.get("title") or "").strip(),
            "location": ((j.get("location") or {}).get("name") or "").strip(),
            "department": ", ".join(depts),
            "compensation": "",
            "url": j.get("absolute_url") or f"https://boards.greenhouse.io/{slug}/jobs/{ext_id}",
            "published_at": j.get("first_published") or j.get("updated_at"),
            "updated_at": j.get("updated_at"),
            "desc": strip_html(j.get("content")),
        })
    return out


def fetch_lever(slug: str, timeout: int = 30) -> List[Dict[str, Any]]:
    url = f"https://api.lever.co/v0/postings/{slug}?mode=json"
    data = _get_json_retry(url, timeout=timeout)
    out = []
    for j in data:
        ext_id = str(j.get("id", ""))
        cats = j.get("categories") or {}
        created_ms = j.get("createdAt")
        pub = (
            dt.datetime.fromtimestamp(created_ms / 1000.0, tz=dt.timezone.utc).isoformat()
            if created_ms
            else None
        )
        list_parts = " ".join(
            f"{lst.get('text', '')} {lst.get('content', '')}" for lst in (j.get("lists") or [])
        )
        raw_full = " ".join(
            p for p in (
                j.get("descriptionPlain") or j.get("description") or "",
                list_parts,
                j.get("additionalPlain") or j.get("additional") or "",
            )
            if p
        )
        salary = j.get("salaryRange") or {}
        comp = (
            f"{salary.get('currency', 'USD')} {salary.get('min')}-{salary.get('max')}"
            if salary.get("min") and salary.get("max")
            else ""
        )
        out.append({
            "external_id": ext_id,
            "internal_req_id": "",
            "title": (j.get("text") or "").strip(),
            "location": (cats.get("location") or j.get("workplaceType") or "").strip(),
            "department": (cats.get("department") or cats.get("team") or "").strip(),
            "compensation": comp,
            "url": j.get("hostedUrl") or f"https://jobs.lever.co/{slug}/{ext_id}",
            "published_at": pub,
            "updated_at": pub,
            "desc": strip_html(raw_full),
        })
    return out


def fetch_ashby(slug: str, timeout: int = 30) -> List[Dict[str, Any]]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true"
    data = _get_json_retry(url, timeout=timeout)
    out = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        ext_id = str(j.get("id", ""))
        comp = ""
        comp_obj = j.get("compensation") or {}
        if isinstance(comp_obj, dict):
            comp = comp_obj.get("compensationTierSummary") or ""
        out.append({
            "external_id": ext_id,
            "internal_req_id": "",
            "title": (j.get("title") or "").strip(),
            "location": (j.get("location") or "").strip(),
            "department": (j.get("department") or j.get("team") or "").strip(),
            "compensation": comp,
            "url": j.get("jobUrl") or f"https://jobs.ashbyhq.com/{slug}/{ext_id}",
            "published_at": j.get("publishedAt"),
            "updated_at": j.get("publishedAt"),
            "desc": strip_html(j.get("descriptionPlain") or j.get("descriptionHtml")),
        })
    return out


FETCHERS = {
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "ashby": fetch_ashby,
}


def fetch_board(ats: str, slug: str, timeout: int = 30) -> List[Dict[str, Any]]:
    if ats not in FETCHERS:
        raise ValueError(f"Unsupported ATS: {ats}")
    return FETCHERS[ats](slug, timeout=timeout)
