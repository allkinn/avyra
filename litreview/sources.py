from __future__ import annotations

import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from typing import Any

import requests
from dotenv import load_dotenv

load_dotenv()

OPENALEX_URL = "https://api.openalex.org/works"
CROSSREF_URL = "https://api.crossref.org/works"
S2_URL = "https://api.semanticscholar.org/graph/v1/paper/search"


def normalize_doi(value: str | None) -> str:
    if not value:
        return ""
    value = value.strip()
    value = re.sub(r"^(https?://)?(dx\.)?doi\.org/", "", value, flags=re.I)
    value = re.sub(r"^doi:\s*", "", value, flags=re.I)
    return value.strip().rstrip(".,; ").lower()


def _year_from_date(value: Any) -> int | None:
    if isinstance(value, str) and len(value) >= 4 and value[:4].isdigit():
        return int(value[:4])
    if isinstance(value, list) and value and str(value[0]).isdigit():
        return int(value[0])
    return None


def _abstract_from_openalex(inverted: dict[str, list[int]] | None) -> str:
    if not isinstance(inverted, dict):
        return ""
    positions: list[tuple[int, str]] = []
    for word, indexes in inverted.items():
        for index in indexes:
            positions.append((index, word))
    return " ".join(word for _, word in sorted(positions))


def _strip_html(value: str | None) -> str:
    if not value:
        return ""
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _record(**kwargs: Any) -> dict[str, Any]:
    result = {
        "title": "", "doi": "", "year": None, "publication_date": "", "date_filter_uncertain": False,
        "authors": "", "venue": "", "publisher": "", "abstract": "", "url": "", "source": "",
        "publication_type": "", "is_retracted": False,
        "citation_count": None, "open_access_pdf": "", "source_ids": [],
    }
    result.update(kwargs)
    result["doi"] = normalize_doi(result.get("doi"))
    return result


def adapt_query_for_plain_search(query: str) -> str:
    """Remove Boolean syntax for providers that accept only plain-text queries."""
    plain = re.sub(r"\b(AND|OR|NOT)\b", " ", query, flags=re.I)
    plain = plain.replace('"', " ").replace("'", " ")
    plain = re.sub(r"[()]+", " ", plain)
    plain = plain.replace("-", " ")
    return re.sub(r"\s+", " ", plain).strip()


def search_openalex(query: str, start_date: date, end_date: date, limit: int, mailto: str = "", *, open_journals: bool = False) -> list[dict[str, Any]]:
    params = {
        "search": query,
        "filter": f"from_publication_date:{start_date.isoformat()},to_publication_date:{end_date.isoformat()}",
        "per-page": min(limit, 100),
        "select": "id,doi,title,publication_year,publication_date,authorships,primary_location,abstract_inverted_index,type,is_retracted,cited_by_count,open_access,biblio",
    }
    if open_journals:
        params["filter"] += ",is_oa:true,type:article"
    if mailto:
        params["mailto"] = mailto
    openalex_key = os.getenv("OPENALEX_API_KEY", "").strip()
    if openalex_key:
        params["api_key"] = openalex_key
    response = requests.get(OPENALEX_URL, params=params, timeout=35, headers={"User-Agent": "AVYRA/0.1.0"})
    response.raise_for_status()
    works = response.json().get("results", [])
    output = []
    for item in works:
        authors = [a.get("author", {}).get("display_name", "") for a in item.get("authorships", [])[:8]]
        location = item.get("primary_location") or {}
        source = location.get("source") or {}
        oa = item.get("open_access") or {}
        output.append(_record(
            title=item.get("title") or "",
            doi=item.get("doi") or "",
            year=item.get("publication_year"),
            publication_date=item.get("publication_date") or "",
            authors=", ".join(a for a in authors if a),
            venue=source.get("display_name") or "",
            publisher=source.get("host_organization_name") or "",
            abstract=_abstract_from_openalex(item.get("abstract_inverted_index")),
            url=item.get("doi") or item.get("id") or "",
            source="OpenAlex",
            publication_type=item.get("type") or "",
            venue_type=source.get("type") or "",
            is_retracted=bool(item.get("is_retracted")),
            citation_count=item.get("cited_by_count"),
            is_open_access=oa.get("is_oa") if isinstance(oa.get("is_oa"), bool) else None,
            oa_status=oa.get("oa_status") or "",
            open_access_pdf=(oa.get("oa_url") or "") if oa.get("is_oa") else "",
            source_ids=[item.get("id", "")],
        ))
    return output


def search_crossref(query: str, start_date: date, end_date: date, limit: int, mailto: str = "") -> list[dict[str, Any]]:
    filters = f"from-pub-date:{start_date.isoformat()},until-pub-date:{end_date.isoformat()},type:journal-article"
    params = {"query.bibliographic": query, "filter": filters, "rows": min(limit, 100), "select": "DOI,title,author,published,created,container-title,publisher,abstract,URL,type,update-to,is-referenced-by-count"}
    if mailto:
        params["mailto"] = mailto
    response = requests.get(CROSSREF_URL, params=params, timeout=35, headers={"User-Agent": f"AVYRA/0.1.0 (mailto:{mailto})" if mailto else "AVYRA/0.1.0"})
    response.raise_for_status()
    items = response.json().get("message", {}).get("items", [])
    output = []
    for item in items:
        authors = []
        for author in item.get("author", [])[:8]:
            full = " ".join(x for x in [author.get("given"), author.get("family")] if x)
            if full:
                authors.append(full)
        pub = item.get("published") or item.get("published-print") or item.get("created") or {}
        date_parts = (pub.get("date-parts") or [[]])[0]
        publication_date = ""
        if len(date_parts) >= 3:
            publication_date = f"{int(date_parts[0]):04d}-{int(date_parts[1]):02d}-{int(date_parts[2]):02d}"
        elif len(date_parts) == 2:
            publication_date = f"{int(date_parts[0]):04d}-{int(date_parts[1]):02d}"
        elif len(date_parts) == 1:
            publication_date = f"{int(date_parts[0]):04d}"
        output.append(_record(
            title=(item.get("title") or [""])[0],
            doi=item.get("DOI") or "",
            year=_year_from_date(date_parts),
            publication_date=publication_date,
            authors=", ".join(authors),
            venue=(item.get("container-title") or [""])[0],
            publisher=item.get("publisher") or "",
            abstract=_strip_html(item.get("abstract")),
            url=item.get("URL") or (f"https://doi.org/{item.get('DOI')}" if item.get("DOI") else ""),
            source="Crossref",
            publication_type=item.get("type") or "",
            is_retracted=any(
                "retraction" in str(entry.get("type", "")).lower()
                for entry in (item.get("update-to") or []) if isinstance(entry, dict)
            ),
            citation_count=item.get("is-referenced-by-count"),
            source_ids=[item.get("DOI", "")],
        ))
    return output


def search_semantic_scholar(query: str, start_date: date, end_date: date, limit: int, api_key: str = "") -> list[dict[str, Any]]:
    fields = ("paperId,title,year,abstract,authors,venue,publicationDate,externalIds,url,"
              "citationCount,openAccessPdf,isOpenAccess,publicationTypes,journal")
    headers = {"User-Agent": "AVYRA/0.1.0"}
    if api_key:
        headers["x-api-key"] = api_key
    response = requests.get(S2_URL, params={"query": query, "fields": fields, "limit": min(limit, 100)}, headers=headers, timeout=35)
    response.raise_for_status()
    output = []
    for item in response.json().get("data", []):
        year = item.get("year")
        pub_date = item.get("publicationDate") or ""
        # Prefer complete publicationDate; fall back to year and flag boundary ambiguity.
        date_is_exact = bool(pub_date and len(pub_date) >= 10)
        if date_is_exact:
            if not (start_date.isoformat() <= pub_date[:10] <= end_date.isoformat()):
                continue
        else:
            if not year or not (start_date.year <= int(year) <= end_date.year):
                continue
        start_boundary_uncertain = bool(
            year and int(year) == start_date.year and start_date > date(start_date.year, 1, 1)
        )
        end_boundary_uncertain = bool(
            year and int(year) == end_date.year and end_date < date(end_date.year, 12, 31)
        )
        date_uncertain = bool(not date_is_exact and (start_boundary_uncertain or end_boundary_uncertain))
        ext = item.get("externalIds") or {}
        pdf = item.get("openAccessPdf") or {}
        journal = item.get("journal") or {}
        journal_name = (journal.get("name") or "") if isinstance(journal, dict) else ""
        publication_types = item.get("publicationTypes") or []
        is_journal_article = "JournalArticle" in publication_types
        open_access = item.get("isOpenAccess")
        output.append(_record(
            title=item.get("title") or "",
            doi=ext.get("DOI") or "",
            year=year,
            publication_date=pub_date,
            date_filter_uncertain=date_uncertain,
            authors=", ".join(a.get("name", "") for a in item.get("authors", [])[:8]),
            venue=journal_name or item.get("venue") or "",
            abstract=item.get("abstract") or "",
            url=item.get("url") or (f"https://doi.org/{ext.get('DOI')}" if ext.get("DOI") else ""),
            source="Semantic Scholar",
            publication_type="article" if is_journal_article else ", ".join(publication_types),
            venue_type="journal" if is_journal_article and journal_name else "",
            citation_count=item.get("citationCount"),
            is_open_access=open_access if isinstance(open_access, bool) else None,
            oa_status=str(pdf.get("status") or "").lower(),
            open_access_pdf=pdf.get("url") or "",
            source_ids=[item.get("paperId", "")],
        ))
    return output


def search_europe_pmc(query: str, start_date: date, end_date: date, limit: int) -> list[dict[str, Any]]:
    response = requests.get("https://www.ebi.ac.uk/europepmc/webservices/rest/search",
        params={"query": query, "format": "json", "resultType": "core", "pageSize": min(limit, 100)},
        timeout=35, headers={"User-Agent": "Avyra/0.1.0"})
    response.raise_for_status()
    output = []
    for item in response.json().get("resultList", {}).get("result", []):
        year = _year_from_date(str(item.get("pubYear") or ""))
        if not year or not start_date.year <= year <= end_date.year:
            continue
        doi = normalize_doi(item.get("doi"))
        pmcid = item.get("pmcid") or ""
        journal = (item.get("journalInfo") or {}).get("journal") or {}
        journal_name = journal.get("title") or ""
        oa = item.get("isOpenAccess")
        types = (item.get("pubTypeList") or {}).get("pubType") or []
        is_journal = bool(journal_name and "journal article" in [str(t).lower() for t in types])
        output.append(_record(title=item.get("title") or "", doi=doi, year=year,
            authors=item.get("authorString") or "", venue=journal_name,
            abstract=_strip_html(item.get("abstractText")), source="Europe PMC",
            publication_type="article" if is_journal else "", venue_type="journal" if is_journal else "",
            is_open_access=True if oa == "Y" else False if oa == "N" else None,
            open_access_pdf=f"https://europepmc.org/articles/{pmcid}" if pmcid and oa == "Y" else "",
            source_ids=[pmcid] if pmcid else []))
    return output


def search_all(query: str, start_date: date, end_date: date, limit: int, enabled_sources: list[str]) -> tuple[list[dict[str, Any]], list[str]]:
    mailto = os.getenv("CONTACT_EMAIL", "").strip()
    results: list[dict[str, Any]] = []
    errors: list[str] = []
    tasks = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        if "Europe PMC" in enabled_sources:
            tasks[pool.submit(search_europe_pmc, query, start_date, end_date, limit)] = "Europe PMC"
        if "OpenAlex OA" in enabled_sources:
            tasks[pool.submit(search_openalex, query, start_date, end_date, limit, mailto, open_journals=True)] = "OpenAlex"
        if "OpenAlex" in enabled_sources:
            tasks[pool.submit(search_openalex, query, start_date, end_date, limit, mailto)] = "OpenAlex"
        if "Crossref" in enabled_sources:
            tasks[pool.submit(search_crossref, adapt_query_for_plain_search(query), start_date, end_date, limit, mailto)] = "Crossref"
        for future in as_completed(tasks):
            source = tasks[future]
            try:
                results.extend(future.result())
            except requests.RequestException as exc:
                status = getattr(getattr(exc, "response", None), "status_code", None)
                if source == "OpenAlex" and status == 429:
                    configured = bool(os.getenv("OPENALEX_API_KEY", "").strip())
                    errors.append("OpenAlex: HTTP 429. " + ("Batas permintaan atau kuota tercapai; tunggu lalu coba lagi dan periksa kuota API key." if configured else "Permintaan dibatasi. Atur OPENALEX_API_KEY di backend dan mulai ulang, lalu periksa kuota jika masih dibatasi."))
                    continue
                detail = f"HTTP {status}" if status else "network or provider error"
                errors.append(f"{source}: {detail}. Check provider availability and API limits.")
            except Exception as exc:
                errors.append(f"{source}: {type(exc).__name__}. Check the provider response and retry.")

    if "Semantic Scholar" in enabled_sources:
        try:
            api_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY", "").strip()
            results.extend(search_semantic_scholar(adapt_query_for_plain_search(query), start_date, end_date, limit, api_key))
        except requests.RequestException as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            detail = f"HTTP {status}" if status else "network or provider error"
            if status == 429:
                errors.append("Semantic Scholar: HTTP 429. Kuota atau batas permintaan tercapai; "
                              "coba lagi nanti atau periksa SEMANTIC_SCHOLAR_API_KEY di backend.")
            else:
                errors.append(f"Semantic Scholar: {detail}. Check provider availability and API limits.")
        except Exception as exc:
            errors.append(f"Semantic Scholar: {type(exc).__name__}. Check the provider response and retry.")
        # Avoid bursty traffic on the public API.
        time.sleep(1.05)
    return results, errors


def deduplicate_papers(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    doi_index: dict[str, dict[str, Any]] = {}
    title_index: dict[str, dict[str, Any]] = {}
    for record in records:
        title_key = re.sub(r"[^a-z0-9]", "", (record.get("title") or "").lower())
        doi = normalize_doi(record.get("doi"))
        existing = doi_index.get(doi) if doi else None
        if existing is None and title_key:
            existing = title_index.get(title_key)
        if existing is None:
            new = dict(record)
            new["doi"] = doi
            new["sources"] = list(dict.fromkeys(record.get("sources") or [record.get("source", "")]))
            new["matched_queries"] = list(dict.fromkeys(record.get("matched_queries") or ([record.get("_query")] if record.get("_query") else [])))
            output.append(new)
            if doi:
                doi_index[doi] = new
            if title_key:
                title_index[title_key] = new
            continue

        for field in ["title", "publication_date", "authors", "venue", "publisher", "abstract", "url", "publication_type", "open_access_pdf"]:
            if not existing.get(field) and record.get(field):
                existing[field] = record[field]
        if not existing.get("year") and record.get("year"):
            existing["year"] = record["year"]
        existing["date_filter_uncertain"] = bool(existing.get("date_filter_uncertain") or record.get("date_filter_uncertain"))
        if not existing.get("doi") and doi:
            existing["doi"] = doi
            doi_index[doi] = existing
        if record.get("citation_count") is not None:
            existing["citation_count"] = max(existing.get("citation_count") or 0, record["citation_count"])
        if existing.get("is_open_access") is None and record.get("is_open_access") is not None:
            existing["is_open_access"] = record["is_open_access"]
            existing["oa_status"] = record.get("oa_status") or ""
        existing["is_retracted"] = bool(existing.get("is_retracted") or record.get("is_retracted"))
        source_values = record.get("sources") or [record.get("source", "")]
        existing["sources"] = list(dict.fromkeys(existing.get("sources", []) + [x for x in source_values if x]))
        query_values = record.get("matched_queries") or ([record.get("_query")] if record.get("_query") else [])
        existing["matched_queries"] = list(dict.fromkeys(existing.get("matched_queries", []) + [x for x in query_values if x]))
    return output
