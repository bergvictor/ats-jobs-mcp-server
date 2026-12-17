from __future__ import annotations

import asyncio
import json
from typing import Callable

import httpx
import pytest

from ats_jobs_mcp import server

REQUIRED_JOB_KEYS = {"id", "title", "location", "department", "employment_type", "remote", "posted_at", "url", "ats"}


def _patch_http(
    monkeypatch: pytest.MonkeyPatch,
    handler: Callable[[httpx.Request], httpx.Response],
) -> None:
    def fake_client(timeout: float = 20.0) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            headers={"User-Agent": server.USER_AGENT, "Accept": "application/json"},
            timeout=timeout,
        )

    monkeypatch.setattr(server, "_client", fake_client)


def test_greenhouse_normalizer_and_department_enrichment(monkeypatch: pytest.MonkeyPatch) -> None:
    seen_ua: list[str] = []
    seen_paths: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen_ua.append(req.headers["user-agent"])
        seen_paths.append(req.url.path)
        if req.url.path.endswith("/jobs"):
            assert req.url.params.get("content") == "false"
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": 101,
                            "title": "Backend Engineer",
                            "location": {"name": "San Francisco, CA"},
                            "departments": [],
                            "metadata": [
                                {"name": "Employment Type", "value": "Full-time"},
                                {"name": "Workplace Type", "value": "Remote"},
                            ],
                            "first_published": "2026-12-05T10:00:00-05:00",
                            "absolute_url": "https://boards.greenhouse.io/acme/jobs/101",
                        },
                        {
                            "id": 102,
                            "title": "Office Manager",
                            "location": {"name": "New York (Not Remote)"},
                            "updated_at": "2026-12-01T08:00:00Z",
                            "absolute_url": "https://boards.greenhouse.io/acme/jobs/102",
                        },
                    ]
                },
            )
        if req.url.path.endswith("/departments"):
            return httpx.Response(
                200,
                json={
                    "departments": [
                        {"name": "No Department", "jobs": [{"id": 102}]},
                        {"name": "Engineering", "jobs": [{"id": 101}]},
                    ]
                },
            )
        return httpx.Response(404)

    _patch_http(monkeypatch, handler)
    res = json.loads(asyncio.run(server.list_company_jobs("Acme", ats="greenhouse")))
    assert all(ua == server.USER_AGENT for ua in seen_ua)
    assert seen_paths == ["/v1/boards/acme/jobs", "/v1/boards/acme/departments"]
    assert res["ats"] == "greenhouse"
    assert res["board_url"] == "https://job-boards.greenhouse.io/acme"
    assert res["total_jobs"] == 2
    first, second = res["jobs"]
    assert set(first.keys()) == REQUIRED_JOB_KEYS
    assert first["id"] == "101"
    assert first["department"] == "Engineering"
    assert first["employment_type"] == "Full-time"
    assert first["remote"] is True
    assert first["posted_at"] == "2026-12-05"
    assert second["department"] is None
    assert second["remote"] is False


def test_lever_ashby_smartrecruiters_recruitee_normalizers(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        host = req.url.host
        if host == "api.lever.co":
            assert req.url.params.get("mode") == "json"
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "lev-1",
                        "text": "Staff Security Engineer",
                        "categories": {
                            "location": "Remote - US",
                            "team": "Security",
                            "commitment": "Full-time",
                        },
                        "workplaceType": "remote",
                        "createdAt": 1765324800000,
                        "hostedUrl": "https://jobs.lever.co/zoox/lev-1",
                    }
                ],
            )
        if host == "api.ashbyhq.com":
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": "ash-1",
                            "title": "Product Designer",
                            "location": "Europe",
                            "department": "Design",
                            "employmentType": "FullTime",
                            "isRemote": True,
                            "isListed": True,
                            "publishedAt": "2026-11-28T12:00:00Z",
                            "jobUrl": "https://jobs.ashbyhq.com/linear/ash-1",
                        },
                        {
                            "id": "ash-hidden",
                            "title": "Confidential",
                            "isListed": False,
                        },
                    ]
                },
            )
        if host == "api.smartrecruiters.com":
            assert req.url.path == "/v1/companies/BoschGroup/postings"
            return httpx.Response(
                200,
                json={
                    "totalFound": 250,
                    "content": [
                        {
                            "id": "sr-9",
                            "name": "Embedded Engineer",
                            "company": {"identifier": "BoschGroup", "name": "Bosch"},
                            "location": {"city": "Stuttgart", "region": "BW", "country": "de", "remote": False},
                            "department": {"label": "Engineering"},
                            "typeOfEmployment": {"label": "Full-time"},
                            "releasedDate": "2026-12-09T09:00:00.000Z",
                        }
                    ],
                },
            )
        if host == "nordicco.recruitee.com":
            return httpx.Response(
                200,
                json={
                    "offers": [
                        {
                            "id": 77,
                            "status": "published",
                            "title": "Data Analyst",
                            "locations": [{"city": "Oslo", "country": "Norway"}],
                            "department": "Analytics",
                            "employment_type_code": "full_time",
                            "remote": True,
                            "hybrid": True,
                            "published_at": "2026-12-03 14:30:00 UTC",
                            "careers_url": "https://nordicco.recruitee.com/o/data-analyst",
                        },
                        {
                            "id": 78,
                            "status": "draft",
                            "title": "Unpublished Role",
                        },
                    ]
                },
            )
        return httpx.Response(404)

    _patch_http(monkeypatch, handler)

    lev = json.loads(asyncio.run(server.list_company_jobs("zoox", ats="lever")))["jobs"][0]
    assert lev["id"] == "lev-1"
    assert lev["department"] == "Security"
    assert lev["employment_type"] == "Full-time"
    assert lev["remote"] is True
    assert lev["posted_at"] == "2025-12-10"
    assert lev["ats"] == "lever"

    ash_res = json.loads(asyncio.run(server.list_company_jobs("linear", ats="ashby")))
    assert ash_res["total_jobs"] == 1
    ash = ash_res["jobs"][0]
    assert ash["id"] == "ash-1"
    assert ash["remote"] is True
    assert ash["ats"] == "ashby"

    sr_res = json.loads(asyncio.run(server.list_company_jobs("BoschGroup", ats="smartrecruiters")))
    assert sr_res["total_jobs"] == 250
    assert sr_res["fetched_jobs"] == 1
    assert sr_res["board_url"] == "https://careers.smartrecruiters.com/BoschGroup"
    sr = sr_res["jobs"][0]
    assert sr["location"] == "Stuttgart, BW, DE"
    assert sr["remote"] is False
    assert sr["url"] == "https://jobs.smartrecruiters.com/BoschGroup/sr-9"

    rec_res = json.loads(asyncio.run(server.list_company_jobs("nordicco", ats="recruitee")))
    assert rec_res["total_jobs"] == 1
    assert rec_res["board_url"] == "https://nordicco.recruitee.com"
    rec = rec_res["jobs"][0]
    assert rec["location"] == "Oslo, Norway"
    assert rec["remote"] is False
    assert rec["posted_at"] == "2026-12-03"


def test_auto_detection_order_filters_and_limit_clamp(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "boards-api.greenhouse.io":
            return httpx.Response(200, json={"jobs": []})
        if req.url.host == "api.ashbyhq.com":
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {
                            "id": f"j-{i}",
                            "title": "Senior Python Engineer" if i % 2 == 0 else "Account Executive",
                            "location": "London, UK" if i < 4 else "Oslo, Norway",
                            "department": "Engineering" if i % 2 == 0 else "Sales",
                            "isRemote": i in (0, 2),
                            "publishedAt": f"2026-12-{(i % 28) + 1:02d}T00:00:00Z",
                            "jobUrl": f"https://jobs.ashbyhq.com/demo/j-{i}",
                        }
                        for i in range(60)
                    ]
                },
            )
        if req.url.host == "api.smartrecruiters.com":
            return httpx.Response(200, json={"totalFound": 1, "content": [{"id": "s1", "name": "Other"}]})
        return httpx.Response(404)

    _patch_http(monkeypatch, handler)

    # Empty greenhouse is skipped; ashby beats smartrecruiters by ATS_ORDER.
    full = json.loads(asyncio.run(server.list_company_jobs("demo", limit=999)))
    assert full["ats"] == "ashby"
    assert full["returned"] == 50
    assert full["jobs"][0]["posted_at"] == "2026-12-28"

    one = json.loads(asyncio.run(server.list_company_jobs("demo", limit=0)))
    assert one["returned"] == 1

    filtered = json.loads(
        asyncio.run(server.list_company_jobs("demo", query="python eng", location="london", remote_only=True))
    )
    assert filtered["matched_jobs"] == 2
    assert {j["id"] for j in filtered["jobs"]} == {"j-0", "j-2"}

    detected = json.loads(asyncio.run(server.detect_company_ats("demo")))
    assert detected["found"] is True
    assert [(m["ats"], m["open_jobs"]) for m in detected["matches"]] == [
        ("ashby", 60),
        ("smartrecruiters", 1),
    ]


def test_search_multi_company_and_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "api.ashbyhq.com" and req.url.path.endswith("/linear"):
            return httpx.Response(
                200,
                json={"jobs": [{"id": "1", "title": "Rust Engineer", "location": "Remote", "isRemote": True}]},
            )
        if req.url.host == "boards-api.greenhouse.io" and req.url.path == "/v1/boards/stripe/jobs":
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {"id": 10, "title": "Security Engineer", "departments": [{"name": "Sec"}]},
                        {"id": 11, "title": "ML Engineer", "departments": [{"name": "ML"}]},
                    ]
                },
            )
        return httpx.Response(404)

    _patch_http(monkeypatch, handler)

    res = json.loads(
        asyncio.run(
            server.search_multi_company_jobs(
                ["stripe", "ashby:linear", "missingco", "bad/slug", "unknown:x"],
                query="engineer",
                limit_per_company=1,
            )
        )
    )
    assert res["queried"] == 5
    assert res["total_matched"] == 3
    assert res["total_returned"] == 2
    assert res["companies"][0]["ats"] == "greenhouse"
    assert res["companies"][0]["returned"] == 1
    assert res["companies"][1]["ats"] == "ashby"
    assert "error" in res["companies"][2]
    assert "error" in res["companies"][3]
    assert "error" in res["companies"][4]

    many = json.loads(asyncio.run(server.search_multi_company_jobs([f"co{i}" for i in range(15)])))
    assert many["queried"] == 10


def test_hiring_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "api.ashbyhq.com":
            return httpx.Response(
                200,
                json={
                    "jobs": [
                        {"id": "1", "title": "A", "department": "Eng", "location": "Oslo", "isRemote": True},
                        {"id": "2", "title": "B", "department": "Eng", "location": "Oslo", "isRemote": False},
                        {"id": "3", "title": "C", "department": "Sales", "location": "London", "isRemote": False},
                        {"id": "4", "title": "D", "department": None, "location": "Oslo", "isRemote": True},
                    ]
                },
            )
        return httpx.Response(404)

    _patch_http(monkeypatch, handler)
    summary = json.loads(asyncio.run(server.get_hiring_summary("acme", ats="ashby")))
    assert summary["total_jobs"] == 4
    assert summary["analyzed_jobs"] == 4
    assert summary["remote_jobs"] == 2
    assert summary["onsite_jobs"] == 2
    assert summary["remote_share_pct"] == 50.0
    assert summary["onsite_share_pct"] == 50.0
    assert summary["departments"] == [{"name": "Eng", "count": 2}, {"name": "Sales", "count": 1}]
    assert summary["top_locations"] == [{"name": "Oslo", "count": 3}, {"name": "London", "count": 1}]


def test_validation_and_error_handling(monkeypatch: pytest.MonkeyPatch) -> None:
    assert "error" in json.loads(asyncio.run(server.list_company_jobs("bad/slug")))
    assert "error" in json.loads(asyncio.run(server.list_company_jobs("stripe", ats="workday")))
    assert "error" in json.loads(asyncio.run(server.list_company_jobs("has_underscore", ats="recruitee")))
    assert "error" in json.loads(asyncio.run(server.search_multi_company_jobs([])))
    assert "error" in json.loads(asyncio.run(server.detect_company_ats("no spaces")))
    assert "error" in json.loads(asyncio.run(server.get_hiring_summary("../etc")))

    _patch_http(monkeypatch, lambda req: httpx.Response(503))
    assert "HTTP 503" in json.loads(asyncio.run(server.list_company_jobs("stripe", ats="greenhouse")))["error"]
    assert "error" in json.loads(asyncio.run(server.detect_company_ats("stripe")))

    def fail_net(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=req)

    _patch_http(monkeypatch, fail_net)
    assert "ConnectError" in json.loads(asyncio.run(server.list_company_jobs("stripe", ats="lever")))["error"]

    _patch_http(monkeypatch, lambda req: httpx.Response(200, content=b"<html>oops</html>"))
    assert "invalid JSON" in json.loads(asyncio.run(server.list_company_jobs("stripe", ats="ashby")))["error"]

    _patch_http(monkeypatch, lambda req: httpx.Response(404))
    assert json.loads(asyncio.run(server.detect_company_ats("ghost"))) == {
        "company_slug": "ghost",
        "found": False,
        "matches": [],
    }
    assert "error" in json.loads(asyncio.run(server.list_company_jobs("ghost")))


def test_mcp_registers_four_read_only_tools() -> None:
    tools = asyncio.run(server.mcp.list_tools())
    assert {t.name for t in tools} == {
        "list_company_jobs",
        "search_multi_company_jobs",
        "detect_company_ats",
        "get_hiring_summary",
    }
    for tool in tools:
        assert tool.annotations is not None
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False
        assert tool.annotations.idempotent_hint is True
        assert tool.annotations.open_world_hint is True
