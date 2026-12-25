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



def test_semantic_scholar_maps_only_explicit_open_journal_metadata(monkeypatch):
    from backend.app.services.idea_sources import eligible
    from litreview.sources import search_semantic_scholar

    article = {"paperId": "s2-1", "title": "DC microgrid", "year": 2024,
               "publicationDate": "2024-05-01", "externalIds": {"DOI": "10.1234/DC"},
               "publicationTypes": ["JournalArticle"], "journal": {"name": "Energy Journal"},
               "isOpenAccess": True, "openAccessPdf": {"url": "https://example.org/paper.pdf", "status": "GOLD"}}

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"data": [article, {**article, "isOpenAccess": None},
                             {**article, "journal": None},
                             {**article, "publicationTypes": ["Conference"]}]}

    def get(url, *, params, headers, timeout):
        assert "isOpenAccess" in params["fields"] and "journal" in params["fields"]
        assert headers["x-api-key"] == "server-key"
        assert "server-key" not in url
        return Response()

    monkeypatch.setattr("litreview.sources.requests.get", get)
    records = search_semantic_scholar("DC microgrid", date(2024, 1, 1), date(2024, 12, 31), 20, "server-key")
    assert len(records) == 4
    assert records[0]["doi"] == "10.1234/dc"
    assert records[0]["oa_status"] == "gold"
    assert records[0]["source"] == "Semantic Scholar"
    assert eligible(records[0])
    assert not any(eligible(record) for record in records[1:])



def test_semantic_scholar_rate_limit_keeps_primary_results(monkeypatch):
    from litreview import sources

    monkeypatch.setenv("SEMANTIC_SCHOLAR_API_KEY", "not-for-output")
    monkeypatch.setattr(sources, "search_crossref", lambda *args: [
        {"title": "Retained", "doi": "10.1234/retained", "source": "Crossref"}])

    def limited(*args):
        response = requests.Response()
        response.status_code = 429
        raise requests.HTTPError("secret=not-for-output", response=response)

    monkeypatch.setattr(sources, "search_semantic_scholar", limited)
    monkeypatch.setattr(sources.time, "sleep", lambda seconds: None)
    results, warnings = sources.search_all("microgrid", date(2024, 1, 1), date(2024, 12, 31),
                                          25, ["Crossref", "Semantic Scholar"])
    assert results[0]["doi"] == "10.1234/retained"
    assert "Semantic Scholar: HTTP 429" in warnings[0]
    assert "not-for-output" not in warnings[0]
