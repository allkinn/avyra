from __future__ import annotations

from datetime import date

import requests

from litreview.sources import adapt_query_for_plain_search, deduplicate_papers, normalize_doi, search_all


def test_normalize_doi_accepts_resolver_and_prefix_forms() -> None:
    assert normalize_doi("https://doi.org/10.1234/ABC.") == "10.1234/abc"
    assert normalize_doi("doi: 10.1234/ABC") == "10.1234/abc"


def test_plain_search_adapter_removes_boolean_operators() -> None:
    query = adapt_query_for_plain_search('"dc microgrid" AND "load-shedding"')
    assert query == "dc microgrid load shedding"
    assert "AND" not in query


def test_deduplication_unifies_sources_and_queries() -> None:
    rows = [
        {"title": "A Study on DC Microgrids", "doi": "10.1/a", "source": "OpenAlex", "_query": "dc microgrid"},
        {"title": "A Study on DC Microgrids", "doi": "https://doi.org/10.1/a", "source": "Crossref", "_query": "fault diagnosis"},
    ]
    unique = deduplicate_papers(rows)
    assert len(unique) == 1
    assert set(unique[0]["sources"]) == {"OpenAlex", "Crossref"}
    assert set(unique[0]["matched_queries"]) == {"dc microgrid", "fault diagnosis"}


def test_provider_error_message_does_not_leak_request_url(monkeypatch) -> None:
    secret_url = "https://api.openalex.org/works?api_key=secret-token"

    def fail_provider(*args, **kwargs):
        response = requests.Response()
        response.status_code = 401
        error = requests.HTTPError(f"401 Client Error: Unauthorized for url: {secret_url}")
        error.response = response
        raise error

    monkeypatch.setattr("litreview.sources.search_openalex", fail_provider)
    _results, errors = search_all(
        query="dc microgrid",
        start_date=date(2021, 1, 1),
        end_date=date(2026, 1, 1),
        limit=10,
        enabled_sources=["OpenAlex"],
    )
    assert errors
    assert "HTTP 401" in errors[0]
    assert "secret-token" not in errors[0]


def test_europe_pmc_open_article_and_non_open(monkeypatch):
    from litreview.sources import search_europe_pmc
    from backend.app.services.idea_sources import eligible

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            article = {"title": "Solar system", "doi": "10.1234/solar", "pubYear": "2024",
                       "pmcid": "PMC123456", "isOpenAccess": "Y",
                       "journalInfo": {"journal": {"title": "Energy Journal"}},
                       "pubTypeList": {"pubType": ["Journal Article"]}}
            return {"resultList": {"result": [article, {**article, "isOpenAccess": "N"}]}}

    monkeypatch.setattr("litreview.sources.requests.get", lambda *a, **kw: Response())
    records = search_europe_pmc("solar", date(2020, 1, 1), date(2025, 12, 31), 20)
    assert eligible(records[0])
    assert not eligible(records[1])
    assert records[0]["source"] == "Europe PMC"
