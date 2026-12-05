"""Offline unit tests for Multi-ATS Hiring & Tech-Stack Diff Monitor."""

import datetime as dt
from src.analyzer import diff_company_jobs, eval_gates, extract_stack, strip_html
from src.fetchers import parse_target
from src.main import filter_records


def _sample_job(ext_id="101", title="Senior Data Engineer", desc="Python, Snowflake, dbt, AWS", req="REQ-1"):
    return {
        "external_id": ext_id,
        "internal_req_id": req,
        "title": title,
        "location": "Remote - US",
        "department": "Engineering",
        "compensation": "$160k - $190k",
        "url": f"https://example.com/jobs/{ext_id}",
        "published_at": "2026-11-20T00:00:00Z",
        "updated_at": "2026-11-20T00:00:00Z",
        "desc": desc,
    }


def test_parse_target_formats():
    assert parse_target("ashby:linear") == {"ats": "ashby", "slug": "linear", "name": "Linear"}
    assert parse_target({"ats": "Greenhouse", "slug": "stripe", "name": "Stripe"}) == {
        "ats": "greenhouse",
        "slug": "stripe",
        "name": "Stripe",
    }
    assert parse_target("workday:invalid") is None
    assert parse_target("badformat") is None


def test_strip_html_and_stack_detection():
    clean = strip_html("<p>Build <b>Python</b> &amp; <i>PyTorch</i> LLM pipelines on Snowflake &amp; AWS.</p>")
    assert "Python & PyTorch" in clean
    stack = extract_stack("ML Engineer", clean)
    for tech in ("Python", "PyTorch", "LLM/GenAI", "Snowflake", "AWS"):
        assert tech in stack


def test_deterministic_quality_gates():
    job = _sample_job(
        title="General Application - Future Opportunities",
        desc="Strictly no third-party agencies. Active TS/SCI security clearance required.",
        req="",
    )
    gates = eval_gates("greenhouse", job)
    assert gates["evergreen"] is True
    assert gates["noAgency"] is True
    assert gates["clearanceRequired"] is True


def test_full_diff_lifecycle_new_unchanged_removed_reposted():
    d1 = dt.date(2026, 11, 20)
    d2 = dt.date(2026, 11, 21)
    d3 = dt.date(2026, 11, 22)
    d4 = dt.date(2026, 11, 26)  # 4 days after removal -> REPOSTED

    j1 = _sample_job("101", "Backend Engineer", "Python, PostgreSQL, Docker")
    j2 = _sample_job("102", "AI Platform Engineer", "Python, LLM, Kubernetes", req="REQ-2")
    j3 = _sample_job("103", "Frontend Engineer", "TypeScript, React", req="REQ-3")

    # Day 1: Initial snapshot -> all NEW
    recs1, state1, sum1 = diff_company_jobs("ashby:acme", "ashby", "acme", "Acme", [j1, j2, j3], {}, d1)
    assert sum1["newJobs"] == 3
    assert all(r["changeType"] == "NEW" for r in recs1)

    # Day 2: Same jobs -> all UNCHANGED
    recs2, state2, sum2 = diff_company_jobs("ashby:acme", "ashby", "acme", "Acme", [j1, j2, j3], state1, d2)
    assert sum2["newJobs"] == 0
    assert all(r["changeType"] == "UNCHANGED" for r in recs2)

    # Day 3: j2 disappears -> REMOVED
    recs3, state3, sum3 = diff_company_jobs("ashby:acme", "ashby", "acme", "Acme", [j1, j3], state2, d3)
    assert sum3["removedJobs"] == 1
    rem = [r for r in recs3 if r["changeType"] == "REMOVED"]
    assert len(rem) == 1 and rem[0]["externalId"] == "102"

    # Day 4 (4d later): j2 returns under a cloned external_id ("999") with same title/req -> REPOSTED
    j2_cloned = _sample_job("999", "AI Platform Engineer", "Python, LLM, Kubernetes", req="REQ-2")
    recs4, state4, sum4 = diff_company_jobs("ashby:acme", "ashby", "acme", "Acme", [j1, j3, j2_cloned], state3, d4)
    assert sum4["repostedJobs"] == 1
    rep = [r for r in recs4 if r["changeType"] == "REPOSTED"]
    assert len(rep) == 1 and rep[0]["repostCount"] == 1


def test_circuit_breaker_prevents_empty_wipeout():
    d1 = dt.date(2026, 11, 20)
    d2 = dt.date(2026, 11, 21)
    jobs = [_sample_job(str(i), f"Engineer {i}", "Python, AWS", req=f"R{i}") for i in range(4)]
    _, state1, _ = diff_company_jobs("lever:acme", "lever", "acme", "Acme", jobs, {}, d1)

    # Transient API glitch returns 0 jobs -> circuit breaker preserves state1 cleanly
    recs2, state2, sum2 = diff_company_jobs("lever:acme", "lever", "acme", "Acme", [], state1, d2)
    assert sum2["circuitBreakerTripped"] is True
    assert recs2 == []
    assert state2 == state1


def test_record_filtering():
    d1 = dt.date(2026, 11, 26)
    j1 = _sample_job("1", "ML Engineer", "PyTorch, LLM, Python")
    j2 = _sample_job("2", "General Application", "Strictly no third-party agencies", req="")
    recs, _, _ = diff_company_jobs("greenhouse:acme", "greenhouse", "acme", "Acme", [j1, j2], {}, d1)

    filtered = filter_records(
        recs,
        {"stackFilter": ["PyTorch"], "excludeEvergreen": True, "excludeNoAgency": True},
    )
    assert len(filtered) == 1
    assert filtered[0]["title"] == "ML Engineer"
    assert "contentHash" not in filtered[0]


def test_empty_input_falls_back_to_default_targets(monkeypatch):
    from src import main as ats_main

    seen = []

    def fake_fetch(ats, slug):
        seen.append((ats, slug))
        return [_sample_job(f"{ats}-{slug}-1", "Platform Engineer", "Python, AWS")]

    monkeypatch.setattr(ats_main, "fetch_board", fake_fetch)
    rows, _, summaries = ats_main.run_pipeline({}, {})

    assert seen == [("greenhouse", "discord"), ("ashby", "linear"), ("lever", "turvo")]
    assert len(summaries) == 3
    assert len(rows) == 3


def test_parse_target_full_urls():
    assert parse_target("https://boards.greenhouse.io/discord") == {
        "ats": "greenhouse",
        "slug": "discord",
        "name": "Discord",
    }
    assert parse_target("https://job-boards.greenhouse.io/stripe") == {
        "ats": "greenhouse",
        "slug": "stripe",
        "name": "Stripe",
    }
    assert parse_target("https://jobs.lever.co/turvo") == {
        "ats": "lever",
        "slug": "turvo",
        "name": "Turvo",
    }
    assert parse_target("https://jobs.ashbyhq.com/linear") == {
        "ats": "ashby",
        "slug": "linear",
        "name": "Linear",
    }
    assert parse_target(123) is None
    assert parse_target({}) is None


def test_mangled_targets_fall_back_to_default_targets(monkeypatch):
    from src import main as ats_main

    for mangled in ([2, 1, 3], ["2", "1", "3"]):
        seen = []

        def fake_fetch(ats, slug):
            seen.append((ats, slug))
            return [_sample_job(f"{ats}-{slug}-1", "Platform Engineer", "Python, AWS")]

        monkeypatch.setattr(ats_main, "fetch_board", fake_fetch)
        rows, _, summaries = ats_main.run_pipeline({"targets": mangled}, {})

        assert seen == [("greenhouse", "discord"), ("ashby", "linear"), ("lever", "turvo")]
        assert len(summaries) == 3
        assert len(rows) == 3

    parsed, skipped, used_defaults = ats_main.resolve_targets('["ashby:linear", "bad"]')
    assert parsed == [{"ats": "ashby", "slug": "linear", "name": "Linear"}]
    assert skipped == 1
    assert used_defaults is False
