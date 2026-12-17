from __future__ import annotations

import asyncio
from collections import Counter
from datetime import datetime, timezone
import json
import re
from typing import Any
from urllib.parse import quote

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from ats_jobs_mcp import __version__

USER_AGENT = "ats-jobs-mcp-server victor.berg@vimplement.com"
ATS_ORDER = ("greenhouse", "lever", "ashby", "smartrecruiters", "recruitee")
MAX_LIMIT = 50
MAX_COMPANIES = 10
SR_PAGE_SIZE = 100

_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")
_DNS_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_WS_RE = re.compile(r"\s+")
_REMOTE_RE = re.compile(r"\bremote\b", re.IGNORECASE)
_NOT_REMOTE_RE = re.compile(r"\bnot\s+remote\b", re.IGNORECASE)
_ISO_DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")

READ_ONLY = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=True,
)

mcp = MCPServer("ats-jobs-mcp-server", version=__version__)


def _json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def _clamp(value: int, low: int = 1, high: int = MAX_LIMIT) -> int:
    return max(low, min(high, value))


def _clean(val: Any) -> str | None:
    if val is None:
        return None
    text = _WS_RE.sub(" ", str(val)).strip()
    return text or None


def _iso_date(val: Any) -> str | None:
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        ts = val / 1000.0 if abs(val) > 1e11 else float(val)
        try:
            return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
        except (OSError, OverflowError, ValueError):
            return None
    text = _clean(val)
    if not text:
        return None
    if match := _ISO_DATE_RE.match(text):
        return match.group(1)
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).strftime("%Y-%m-%d")
    except ValueError:
        return None


def _has_remote_text(val: str | None) -> bool:
    return bool(val and _REMOTE_RE.search(val) and not _NOT_REMOTE_RE.search(val))


def _validate_slug(raw: str) -> str | None:
    slug = raw.strip()
    return slug if _SLUG_RE.match(slug) else None


def _client(timeout: float = 20.0) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=timeout,
        follow_redirects=True,
    )


def _format_error(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        return f"Upstream returned HTTP {exc.response.status_code}."
    if isinstance(exc, httpx.RequestError):
        return f"Network request failed: {type(exc).__name__}."
    return "Upstream returned an invalid JSON response."


def _parse_greenhouse(slug: str, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise ValueError("Invalid Greenhouse payload")
    jobs: list[dict[str, Any]] = []
    for raw in payload["jobs"]:
        if not isinstance(raw, dict) or raw.get("id") is None:
            continue
        title = _clean(raw.get("title"))
        if not title:
            continue
        loc_obj = raw.get("location") if isinstance(raw.get("location"), dict) else {}
        location = _clean(loc_obj.get("name"))
        depts = [
            name
            for d in (raw.get("departments") or [])
            if isinstance(d, dict) and (name := _clean(d.get("name")))
        ]
        meta_dept: str | None = None
        employment: str | None = None
        meta_remote = False
        for field in raw.get("metadata") or []:
            if not isinstance(field, dict):
                continue
            fname = (_clean(field.get("name")) or "").lower()
            fval_raw = field.get("value")
            if isinstance(fval_raw, list):
                fval = ", ".join(s for x in fval_raw if (s := _clean(x))) or None
            else:
                fval = _clean(fval_raw)
            if not fname or not fval:
                continue
            if not meta_dept and any(k in fname for k in ("department", "category", "categories", "team", "function")):
                meta_dept = fval
            if not employment and any(k in fname for k in ("employment", "job type", "time type", "commitment", "contract")):
                employment = fval
            if any(k in fname for k in ("workplace", "remote", "location type", "work type", "work model")) and fval.lower() == "remote":
                meta_remote = True
        jobs.append({
            "id": str(raw["id"]),
            "title": title,
            "location": location,
            "department": depts[0] if depts else meta_dept,
            "employment_type": employment,
            "remote": meta_remote or _has_remote_text(location),
            "posted_at": _iso_date(raw.get("first_published") or raw.get("updated_at")),
            "url": _clean(raw.get("absolute_url")),
            "ats": "greenhouse",
        })
    return {
        "ats": "greenhouse",
        "slug": slug,
        "board_url": f"https://job-boards.greenhouse.io/{quote(slug, safe='')}",
        "total_jobs": len(jobs),
        "jobs": jobs,
    }


def _parse_lever(slug: str, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, list):
        raise ValueError("Invalid Lever payload")
    jobs: list[dict[str, Any]] = []
    for raw in payload:
        if not isinstance(raw, dict) or not raw.get("id"):
            continue
        title = _clean(raw.get("text"))
        if not title:
            continue
        cats = raw.get("categories") if isinstance(raw.get("categories"), dict) else {}
        all_locs = cats.get("allLocations") if isinstance(cats.get("allLocations"), list) else []
        location = _clean(cats.get("location")) or next((s for x in all_locs if (s := _clean(x))), None)
        workplace = (_clean(raw.get("workplaceType")) or "").lower()
        jobs.append({
            "id": str(raw["id"]),
            "title": title,
            "location": location,
            "department": _clean(cats.get("department")) or _clean(cats.get("team")),
            "employment_type": _clean(cats.get("commitment")),
            "remote": workplace == "remote" or _has_remote_text(location),
            "posted_at": _iso_date(raw.get("createdAt") or raw.get("updatedAt")),
            "url": _clean(raw.get("hostedUrl")) or _clean(raw.get("applyUrl")),
            "ats": "lever",
        })
    return {
        "ats": "lever",
        "slug": slug,
        "board_url": f"https://jobs.lever.co/{quote(slug, safe='')}",
        "total_jobs": len(jobs),
        "jobs": jobs,
    }


def _parse_ashby(slug: str, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise ValueError("Invalid Ashby payload")
    jobs: list[dict[str, Any]] = []
    for raw in payload["jobs"]:
        if not isinstance(raw, dict) or not raw.get("id") or raw.get("isListed") is False:
            continue
        title = _clean(raw.get("title"))
        if not title:
            continue
        location = _clean(raw.get("location"))
        workplace = (_clean(raw.get("workplaceType")) or "").lower()
        jobs.append({
            "id": str(raw["id"]),
            "title": title,
            "location": location,
            "department": _clean(raw.get("department")) or _clean(raw.get("team")),
            "employment_type": _clean(raw.get("employmentType")),
            "remote": raw.get("isRemote") is True or workplace == "remote" or _has_remote_text(location),
            "posted_at": _iso_date(raw.get("publishedAt") or raw.get("updatedAt")),
            "url": _clean(raw.get("jobUrl")) or _clean(raw.get("applyUrl")),
            "ats": "ashby",
        })
    return {
        "ats": "ashby",
        "slug": slug,
        "board_url": f"https://jobs.ashbyhq.com/{quote(slug, safe='')}",
        "total_jobs": len(jobs),
        "jobs": jobs,
    }


def _parse_smartrecruiters(slug: str, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("content"), list):
        raise ValueError("Invalid SmartRecruiters payload")
    content = payload["content"]
    ident = next(
        (
            cid
            for item in content
            if isinstance(item, dict)
            and isinstance(item.get("company"), dict)
            and (cid := _clean(item["company"].get("identifier")))
        ),
        slug,
    )
    jobs: list[dict[str, Any]] = []
    for raw in content:
        if not isinstance(raw, dict) or not raw.get("id"):
            continue
        title = _clean(raw.get("name"))
        if not title:
            continue
        jid = str(raw["id"])
        loc_obj = raw.get("location") if isinstance(raw.get("location"), dict) else {}
        country = _clean(loc_obj.get("country"))
        raw_loc = _clean(loc_obj.get("fullLocation")) or ", ".join(
            p for p in (_clean(loc_obj.get("city")), _clean(loc_obj.get("region")), country.upper() if country else None) if p
        )
        location = raw_loc or None
        dept_obj = raw.get("department") if isinstance(raw.get("department"), dict) else {}
        fn_obj = raw.get("function") if isinstance(raw.get("function"), dict) else {}
        emp_obj = raw.get("typeOfEmployment") if isinstance(raw.get("typeOfEmployment"), dict) else {}
        jobs.append({
            "id": jid,
            "title": title,
            "location": location,
            "department": _clean(dept_obj.get("label")) or _clean(fn_obj.get("label")),
            "employment_type": _clean(emp_obj.get("label")) or _clean(emp_obj.get("id")),
            "remote": loc_obj.get("remote") is True or _has_remote_text(location),
            "posted_at": _iso_date(raw.get("releasedDate")),
            "url": f"https://jobs.smartrecruiters.com/{quote(ident, safe='')}/{quote(jid, safe='')}",
            "ats": "smartrecruiters",
        })
    total_found = payload.get("totalFound")
    total_jobs = max(int(total_found) if isinstance(total_found, int) else 0, len(jobs))
    return {
        "ats": "smartrecruiters",
        "slug": ident,
        "board_url": f"https://careers.smartrecruiters.com/{quote(ident, safe='')}",
        "total_jobs": total_jobs,
        "jobs": jobs,
    }


def _parse_recruitee(slug: str, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("offers"), list):
        raise ValueError("Invalid Recruitee payload")
    jobs: list[dict[str, Any]] = []
    for raw in payload["offers"]:
        if not isinstance(raw, dict) or raw.get("id") is None:
            continue
        if raw.get("status") not in (None, "published"):
            continue
        title = _clean(raw.get("title"))
        if not title:
            continue
        location = _clean(raw.get("location"))
        if not location:
            for loc in raw.get("locations") or []:
                if not isinstance(loc, dict):
                    continue
                parts = list(dict.fromkeys(p for k in ("city", "state", "country") if (p := _clean(loc.get(k)))))
                if location := (", ".join(parts) or _clean(loc.get("name"))):
                    break
        is_hybrid = raw.get("hybrid") is True
        is_remote = (not is_hybrid) and (raw.get("remote") is True or _has_remote_text(location))
        jobs.append({
            "id": str(raw["id"]),
            "title": title,
            "location": location,
            "department": _clean(raw.get("department")),
            "employment_type": _clean(raw.get("employment_type_code")),
            "remote": is_remote,
            "posted_at": _iso_date(raw.get("published_at") or raw.get("created_at")),
            "url": _clean(raw.get("careers_url")) or _clean(raw.get("careers_apply_url")),
            "ats": "recruitee",
        })
    return {
        "ats": "recruitee",
        "slug": slug,
        "board_url": f"https://{slug}.recruitee.com",
        "total_jobs": len(jobs),
        "jobs": jobs,
    }


async def _fetch_board(client: httpx.AsyncClient, ats: str, raw_slug: str) -> dict[str, Any] | None:
    # SmartRecruiters company identifiers are case-sensitive (e.g. BoschGroup).
    slug = raw_slug if ats == "smartrecruiters" else raw_slug.lower()
    enc = quote(slug, safe="")
    params: dict[str, Any] | None = None

    if ats == "greenhouse":
        url = f"https://boards-api.greenhouse.io/v1/boards/{enc}/jobs"
        params = {"content": "false"}
        parser = _parse_greenhouse
    elif ats == "lever":
        url = f"https://api.lever.co/v0/postings/{enc}"
        params = {"mode": "json"}
        parser = _parse_lever
    elif ats == "ashby":
        url = f"https://api.ashbyhq.com/posting-api/job-board/{enc}"
        parser = _parse_ashby
    elif ats == "smartrecruiters":
        url = f"https://api.smartrecruiters.com/v1/companies/{enc}/postings"
        params = {"limit": SR_PAGE_SIZE, "offset": 0}
        parser = _parse_smartrecruiters
    elif ats == "recruitee":
        if not _DNS_LABEL_RE.match(slug):
            return None
        url = f"https://{slug}.recruitee.com/api/offers/"
        parser = _parse_recruitee
    else:
        raise ValueError(f"Unsupported ATS: {ats}")

    resp = await client.get(url, params=params)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return parser(slug, resp.json())


async def _enrich_greenhouse_departments(client: httpx.AsyncClient, board: dict[str, Any]) -> None:
    # Greenhouse omits inline departments on /jobs for many boards when content=false.
    if board["ats"] != "greenhouse" or not board["jobs"] or any(j["department"] for j in board["jobs"]):
        return
    try:
        resp = await client.get(f"https://boards-api.greenhouse.io/v1/boards/{quote(board['slug'], safe='')}/departments")
        if resp.status_code != 200:
            return
        payload = resp.json()
    except (httpx.RequestError, ValueError):
        return
    if not isinstance(payload, dict) or not isinstance(payload.get("departments"), list):
        return
    by_id: dict[str, str] = {}
    for dept in payload["departments"]:
        if not isinstance(dept, dict):
            continue
        name = _clean(dept.get("name"))
        if not name or name.lower() == "no department":
            continue
        for job in dept.get("jobs") or []:
            if isinstance(job, dict) and job.get("id") is not None:
                by_id.setdefault(str(job["id"]), name)
    for job in board["jobs"]:
        if not job["department"] and job["id"] in by_id:
            job["department"] = by_id[job["id"]]


async def _probe_all(client: httpx.AsyncClient, raw_slug: str) -> list[tuple[dict[str, Any] | None, str | None]]:
    async def one(ats: str) -> tuple[dict[str, Any] | None, str | None]:
        try:
            return await _fetch_board(client, ats, raw_slug), None
        except (httpx.HTTPStatusError, httpx.RequestError, ValueError) as exc:
            return None, _format_error(exc)

    return list(await asyncio.gather(*(one(ats) for ats in ATS_ORDER)))


async def _resolve_board(
    client: httpx.AsyncClient,
    raw_slug: str,
    ats: str = "auto",
) -> tuple[dict[str, Any] | None, str | None]:
    norm_ats = ats.strip().lower() or "auto"
    if norm_ats != "auto":
        if norm_ats not in ATS_ORDER:
            return None, f"Invalid ats: {ats}. Expected 'auto' or one of {', '.join(ATS_ORDER)}."
        if norm_ats == "recruitee" and not _DNS_LABEL_RE.match(raw_slug.lower()):
            return None, f"Invalid Recruitee subdomain slug: {raw_slug}."
        try:
            board = await _fetch_board(client, norm_ats, raw_slug)
        except (httpx.HTTPStatusError, httpx.RequestError, ValueError) as exc:
            return None, _format_error(exc)
        if board is None:
            return None, f"No public {norm_ats} board found for '{raw_slug}'."
        return board, None

    probes = await _probe_all(client, raw_slug)
    errors: list[str] = []
    for board, err in probes:
        if board and board["total_jobs"] > 0:
            return board, None
        if err:
            errors.append(err)
    if len(errors) == len(ATS_ORDER):
        return None, f"All ATS probes failed for '{raw_slug}'. {errors[-1]}"
    return None, f"No public ATS board with open roles found for '{raw_slug}'."


def _filter_jobs(
    jobs: list[dict[str, Any]],
    query: str = "",
    location: str = "",
    remote_only: bool = False,
) -> list[dict[str, Any]]:
    tokens = [t.lower() for t in query.split() if t.strip()]
    loc_needle = location.strip().lower()
    ordered = sorted(jobs, key=lambda j: j["posted_at"] or "", reverse=True)
    matched: list[dict[str, Any]] = []
    for job in ordered:
        if remote_only and not job["remote"]:
            continue
        if tokens:
            haystack = f"{job['title']} {job['department'] or ''} {job['employment_type'] or ''}".lower()
            if not all(tok in haystack for tok in tokens):
                continue
        if loc_needle and loc_needle not in (job["location"] or "").lower():
            continue
        matched.append(job)
    return matched


def _top_counts(jobs: list[dict[str, Any]], field: str, limit: int) -> list[dict[str, Any]]:
    counts = Counter(val for job in jobs if (val := job.get(field)))
    return [{"name": name, "count": count} for name, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]


def _parse_company_spec(spec: str) -> tuple[str, str] | None:
    text = spec.strip()
    if ":" in text:
        ats_part, slug_part = text.split(":", 1)
        slug = _validate_slug(slug_part)
        return (ats_part.strip().lower(), slug) if slug else None
    slug = _validate_slug(text)
    return ("auto", slug) if slug else None


@mcp.tool(annotations=READ_ONLY)
async def list_company_jobs(
    company_slug: str,
    ats: str = "auto",
    query: str = "",
    location: str = "",
    remote_only: bool = False,
    limit: int = 20,
) -> str:
    """List and filter open jobs from a company's public Greenhouse, Lever, Ashby, SmartRecruiters, or Recruitee board."""
    slug = _validate_slug(company_slug)
    if not slug:
        return _json({"error": f"Invalid company_slug: {company_slug}."})
    cap = _clamp(limit)

    async with _client() as client:
        board, err = await _resolve_board(client, slug, ats)
        if err or board is None:
            return _json({"error": err or "Board lookup failed."})
        await _enrich_greenhouse_departments(client, board)

    matched = _filter_jobs(board["jobs"], query=query, location=location, remote_only=remote_only)
    shown = matched[:cap]
    return _json({
        "company_slug": board["slug"],
        "ats": board["ats"],
        "board_url": board["board_url"],
        "total_jobs": board["total_jobs"],
        "fetched_jobs": len(board["jobs"]),
        "matched_jobs": len(matched),
        "returned": len(shown),
        "jobs": shown,
    })


@mcp.tool(annotations=READ_ONLY)
async def search_multi_company_jobs(
    companies: list[str],
    query: str = "",
    location: str = "",
    remote_only: bool = False,
    limit_per_company: int = 10,
) -> str:
    """Search up to 10 company job boards concurrently (accepts 'slug' or 'ats:slug', e.g. 'ashby:linear')."""
    if not companies:
        return _json({"error": "Provide at least one company slug."})
    cap = _clamp(limit_per_company)
    raw_targets = list(dict.fromkeys(c.strip() for c in companies if isinstance(c, str) and c.strip()))[:MAX_COMPANIES]
    if not raw_targets:
        return _json({"error": "Provide at least one non-empty company slug."})

    async def run_one(client: httpx.AsyncClient, raw: str) -> dict[str, Any]:
        parsed = _parse_company_spec(raw)
        if not parsed:
            return {"company_slug": raw, "error": f"Invalid company identifier: {raw}.", "returned": 0, "jobs": []}
        ats_name, slug = parsed
        board, err = await _resolve_board(client, slug, ats_name)
        if err or board is None:
            return {"company_slug": slug, "ats": ats_name, "error": err or "Board lookup failed.", "returned": 0, "jobs": []}
        await _enrich_greenhouse_departments(client, board)
        matched = _filter_jobs(board["jobs"], query=query, location=location, remote_only=remote_only)
        shown = matched[:cap]
        return {
            "company_slug": board["slug"],
            "ats": board["ats"],
            "board_url": board["board_url"],
            "total_jobs": board["total_jobs"],
            "fetched_jobs": len(board["jobs"]),
            "matched_jobs": len(matched),
            "returned": len(shown),
            "jobs": shown,
        }

    async with _client() as client:
        rows = list(await asyncio.gather(*(run_one(client, raw) for raw in raw_targets)))

    return _json({
        "queried": len(rows),
        "total_matched": sum(r.get("matched_jobs", 0) for r in rows),
        "total_returned": sum(r.get("returned", 0) for r in rows),
        "companies": rows,
    })


@mcp.tool(annotations=READ_ONLY)
async def detect_company_ats(company_slug: str) -> str:
    """Detect which of Greenhouse, Lever, Ashby, SmartRecruiters, or Recruitee host a company's public job board."""
    slug = _validate_slug(company_slug)
    if not slug:
        return _json({"error": f"Invalid company_slug: {company_slug}."})

    async with _client() as client:
        probes = await _probe_all(client, slug)

    matches = [
        {
            "ats": board["ats"],
            "slug": board["slug"],
            "open_jobs": board["total_jobs"],
            "board_url": board["board_url"],
        }
        for board, _ in probes
        if board and board["total_jobs"] > 0
    ]
    errors = [err for _, err in probes if err]
    if not matches and len(errors) == len(ATS_ORDER):
        return _json({"error": f"All ATS probes failed for '{slug}'. {errors[-1]}"})
    return _json({
        "company_slug": slug,
        "found": bool(matches),
        "matches": matches,
    })


@mcp.tool(annotations=READ_ONLY)
async def get_hiring_summary(company_slug: str, ats: str = "auto") -> str:
    """Summarize open job counts by department, top locations, and remote vs onsite share for a company."""
    slug = _validate_slug(company_slug)
    if not slug:
        return _json({"error": f"Invalid company_slug: {company_slug}."})

    async with _client() as client:
        board, err = await _resolve_board(client, slug, ats)
        if err or board is None:
            return _json({"error": err or "Board lookup failed."})
        await _enrich_greenhouse_departments(client, board)

    jobs = board["jobs"]
    analyzed = len(jobs)
    remote_jobs = sum(1 for j in jobs if j["remote"])
    onsite_jobs = analyzed - remote_jobs
    remote_pct = round((remote_jobs / analyzed) * 100, 1) if analyzed else 0.0
    onsite_pct = round((onsite_jobs / analyzed) * 100, 1) if analyzed else 0.0

    return _json({
        "company_slug": board["slug"],
        "ats": board["ats"],
        "board_url": board["board_url"],
        "total_jobs": board["total_jobs"],
        "analyzed_jobs": analyzed,
        "remote_jobs": remote_jobs,
        "onsite_jobs": onsite_jobs,
        "remote_share_pct": remote_pct,
        "onsite_share_pct": onsite_pct,
        "departments": _top_counts(jobs, "department", limit=15),
        "top_locations": _top_counts(jobs, "location", limit=10),
    })


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
