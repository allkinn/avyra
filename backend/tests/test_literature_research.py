from __future__ import annotations

import io
from datetime import date

import pymupdf
import requests
from docx import Document

from backend.tests.test_guided_workflow import complete_discovery, create_project


def test_literature_selection_survives_revision_and_becomes_proposal_sources(client, monkeypatch):
    from backend.app.api.v1.routes import literature

    project_id = create_project(client)["id"]
    root = "/api/v1/projects/" + project_id
    assert client.get(root + "/literature").status_code == 409
    complete_discovery(client, project_id)
    data = client.get(root + "/literature").json()
    assert data["version"] == 0
    records = [
        {"doi": "10.1234/low", "title": "Energy networks", "year": 2022, "source": "Crossref"},
        {"doi": "10.1234/high", "title": "Solar microgrid systems", "abstract": "Solar energy", "year": 2023, "source": "OpenAlex", "is_open_access": True, "open_access_pdf": "https://example.org/paper"},
        {"doi": "10.1234/retracted", "title": "Solar microgrid", "is_retracted": True},
    ]
    monkeypatch.setattr(literature, "search_all", lambda *args: (records, ["Crossref: HTTP 429"]))
    response = client.post(root + "/literature/search", json={"query": "solar microgrid", "version": 0})
    assert response.status_code == 200, response.text
    data = response.json()
    assert [item["doi"] for item in data["sources"]] == ["10.1234/high", "10.1234/low"]
    assert data["sources"][0]["matched_terms"] == ["solar", "microgrid"]
    assert data["sources"][0]["is_open_access"] is True
    assert data["sources"][1]["is_open_access"] is None
    assert data["warnings"]
    high_marker = data["sources"][0]["number"]
    selected = client.put(root + "/literature/sources", json={"dois": ["10.1234/high"], "version": data["version"]})
    assert selected.status_code == 200
    assert client.put(root + "/literature/sources", json={"dois": [], "version": 0}).status_code == 409
    client.post(root + "/submit-to-supervisor", json={"topic_brief": "Pengukuran dan analisis energi pada sistem microgrid tenaga surya."}).raise_for_status()
    review = client.post(root + "/supervisor-reviews", json={"feedback_text": "Tambahkan referensi tentang pengujian sensor.", "decision": "changes_requested"}).json()
    assert client.get(root + "/literature").json()["selected_dois"] == ["10.1234/high"]
    client.post(root + "/supervisor-reviews/" + review["id"] + "/resubmit", json={"revision_summary": "Referensi pengujian sensor sudah ditambahkan."}).raise_for_status()
    client.post(root + "/supervisor-reviews", json={"feedback_text": "Topik sudah sesuai dan disetujui.", "decision": "approved"}).raise_for_status()
    client.post(root + "/start-proposal").raise_for_status()
    proposal = client.get(root + "/proposal").json()
    assert proposal["selected_dois"] == ["10.1234/high"]
    assert next(item for item in proposal["sources"] if item["doi"] == "10.1234/high")["number"] == high_marker
    sections = {"bab1": f"Latar [S{high_marker}]", "bab2": "", "bab3": ""}
    saved = client.put(root + "/proposal", json={"sections": sections, "version": proposal["version"]}).json()
    protected = client.post(root + "/literature/remove", json={"doi": "10.1234/high", "version": saved["version"]})
    assert protected.status_code == 409
    removed = client.post(root + "/literature/remove", json={"doi": "10.1234/low", "version": saved["version"]})
    assert removed.status_code == 200
    assert [item["doi"] for item in removed.json()["sources"]] == ["10.1234/high"]


def test_document_extraction_stays_local_and_handles_bad_files(client, monkeypatch):
    from backend.app.api.v1.routes import literature

    pid = create_project(client)["id"]
    complete_discovery(client, pid)
    url = f"/api/v1/projects/{pid}/literature/document?filename="
    monkeypatch.setattr(literature, "search_all", lambda *args: (_ for _ in ()).throw(AssertionError("network called")))
    response = client.post(url + "idea.txt", content=b"solar microgrid energy sensor solar microgrid inverter")
    assert response.status_code == 200
    assert "solar" in response.json()["suggested_terms"]
    doc = Document()
    doc.add_paragraph("Sensor monitoring microgrid energy voltage current")
    buffer = io.BytesIO()
    doc.save(buffer)
    assert client.post(url + "idea.docx", content=buffer.getvalue()).status_code == 200
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Microgrid solar energy monitoring. " * 5)
    assert client.post(url + "idea.pdf", content=pdf.tobytes()).status_code == 200
    assert client.post(url + "scan.pdf", content=b"invalid").status_code == 422
    assert client.post(url + "bad.exe", content=b"file").status_code == 422
    assert client.post(url + "big.txt", content=b"a" * (5 * 1024 * 1024 + 1)).status_code == 413


def test_partial_sciencedirect_failure_and_failed_search_do_not_remove_sources(client, monkeypatch):
    from backend.app.api.v1.routes import literature

    pid = create_project(client)["id"]
    complete_discovery(client, pid)
    url = f"/api/v1/projects/{pid}/literature"
    client.get(url)
    monkeypatch.setenv("ELSEVIER_API_KEY", "secret-key")
    monkeypatch.setattr(literature, "search_all", lambda *args: ([{"doi": "10.1234/a", "title": "Sensor system"}], []))
    monkeypatch.setattr(literature, "search_sciencedirect", lambda *args: (_ for _ in ()).throw(requests.ConnectionError("secret-key")))
    result = client.post(url + "/search", json={"query": "sensor system", "version": 0, "use_sciencedirect": True})
    assert result.status_code == 200
    assert "ScienceDirect" in result.json()["warnings"][0]
    assert "secret-key" not in result.text
    monkeypatch.setattr(literature, "search_all", lambda *args: ([], ["OpenAlex: failed", "Crossref: failed", "Semantic Scholar: failed", "Europe PMC: failed"]))
    failed = client.post(url + "/search", json={"query": "sensor system", "version": 1})
    assert failed.status_code == 502
    assert client.get(url).json()["sources"][0]["doi"] == "10.1234/a"


def test_sciencedirect_request_uses_backend_credentials_and_maps_metadata(monkeypatch):
    from backend.app.api.v1.routes import literature

    monkeypatch.setenv("ELSEVIER_API_KEY", "private-key")
    monkeypatch.setenv("ELSEVIER_INST_TOKEN", "private-inst-token")

    def put(url, *, json, headers, timeout, allow_redirects):
        assert url == "https://api.elsevier.com/content/search/sciencedirect"
        assert json["qs"] == "microgrid"
        assert json["date"] == "2020-2024"
        assert json["display"]["show"] == 25
        assert allow_redirects is False
        assert "private-key" not in url and "private-inst-token" not in url
        assert headers["X-ELS-APIKey"] == "private-key"
        assert headers["X-ELS-Insttoken"] == "private-inst-token"

        class Result:
            def raise_for_status(self):
                pass

            def json(self):
                return {"resultsFound": 1, "results": [{"doi": "10.1234/A", "title": "Microgrid", "publicationDate": "2024-01-01", "sourceTitle": "Journal", "authors": [{"order": 0, "name": "Ani"}, {"order": 1, "name": "Budi"}], "openAccess": True}]}

        return Result()

    monkeypatch.setattr(literature.requests, "put", put)
    papers = literature.search_sciencedirect("microgrid", 2020, 2024)
    assert papers[0]["doi"] == "10.1234/a"
    assert papers[0]["year"] == 2024
    assert papers[0]["authors"] == "Ani, Budi"
    assert papers[0]["venue"] == "Journal"
    assert papers[0]["is_open_access"] is True


def test_sciencedirect_duplicate_keeps_both_provider_labels_and_selected_marker(client, monkeypatch):
    from backend.app.api.v1.routes import literature

    pid = create_project(client)["id"]
    complete_discovery(client, pid)
    url = f"/api/v1/projects/{pid}/literature"
    client.get(url)
    monkeypatch.setattr(literature, "search_all", lambda *a: ([{"doi": "10.1234/a", "title": "Microgrid", "source": "Crossref"}], []))
    first = client.post(url + "/search", json={"query": "solar microgrid", "version": 0}).json()
    client.put(url + "/sources", json={"dois": ["10.1234/a"], "version": 1}).raise_for_status()
    monkeypatch.setattr(literature, "search_sciencedirect", lambda *a: [{"doi": "10.1234/a", "title": "Microgrid", "source": "ScienceDirect", "is_open_access": True}])
    response = client.post(url + "/search", json={"query": "solar microgrid", "version": 2, "use_sciencedirect": True})
    assert response.status_code == 200
    data = response.json()
    assert data["selected_dois"] == ["10.1234/a"]
    assert data["sources"][0]["number"] == first["sources"][0]["number"]
    assert set(data["sources"][0]["sources"]) == {"Crossref"}
    assert "dinonaktifkan" in data["warnings"][0]


def test_year_filter_reaches_providers_and_rejects_invalid_range(client, monkeypatch):
    from backend.app.api.v1.routes import literature

    pid = create_project(client)["id"]
    complete_discovery(client, pid)
    url = f"/api/v1/projects/{pid}/literature"
    client.get(url)
    calls = []
    monkeypatch.setattr(literature, "search_all", lambda *args: (calls.append(args) or [], []))
    monkeypatch.setattr(literature, "search_sciencedirect", lambda *args: calls.append(args) or [])
    response = client.post(url + "/search", json={"query": "solar microgrid", "version": 0, "year_from": 2020, "year_to": 2024, "use_sciencedirect": True})
    assert response.status_code == 200
    assert calls[0][1:3] == (date(2020, 1, 1), date(2024, 12, 31))
    assert len(calls) == 1
    bad = client.post(url + "/search", json={"query": "solar microgrid", "version": 1, "year_from": 2024, "year_to": 2020})
    assert bad.status_code == 422
    assert len(calls) == 1


def test_ris_export_selected_sources_and_single_source(client, monkeypatch):
    from backend.app.api.v1.routes import literature

    pid = create_project(client)["id"]
    complete_discovery(client, pid)
    url = f"/api/v1/projects/{pid}/literature"
    client.get(url)
    monkeypatch.setattr(literature, "search_all", lambda *a: ([
        {"doi": "10.1234/a", "title": "Sensor Study", "authors": "Ani, Budi", "year": 2024, "venue": "Journal"},
        {"doi": "10.1234/b", "title": "Other Study"}], []))
    client.post(url + "/search", json={"query": "sensor study", "version": 0}).raise_for_status()
    client.put(url + "/sources", json={"dois": ["10.1234/a"], "version": 1}).raise_for_status()
    result = client.get(url + "/citations.ris")
    assert result.status_code == 200
    assert 'attachment;' in result.headers['content-disposition']
    assert "TI  - Sensor Study" in result.text and "AU  - Ani" in result.text and "AU  - Budi" in result.text
    assert "DO  - 10.1234/a" in result.text and "Other Study" not in result.text
    single = client.get(url + "/citations.ris", params={"doi": "10.1234/b"})
    assert single.status_code == 200 and "Other Study" in single.text
    assert client.get(url + "/citations.ris", params={"doi": "10.9999/no"}).status_code == 404


def test_sciencedirect_download_requires_valid_pdf_and_honors_denial(client, monkeypatch):
    from backend.app.api.v1.routes import literature

    pid = create_project(client)["id"]
    complete_discovery(client, pid)
    url = f"/api/v1/projects/{pid}/literature"
    client.get(url)
    monkeypatch.setattr(literature, "search_all", lambda *a: ([{"doi": "10.1234/a", "title": "Paper"}], []))
    client.post(url + "/search", json={"query": "sensor paper", "version": 0}).raise_for_status()
    monkeypatch.setenv("ELSEVIER_API_KEY", "private-key")

    class FakeResponse:
        def __init__(self, status, content):
            self.status_code = status
            self.content = content
        def iter_content(self, chunk_size):
            yield self.content
        def close(self):
            pass

    calls = []
    def get(endpoint, **kwargs):
        calls.append((endpoint, kwargs))
        return FakeResponse(200, b"%PDF-1.4\nexample")
    monkeypatch.setattr(literature.requests, "get", get)
    result = client.get(url + "/sciencedirect.pdf", params={"doi": "10.1234/a"})
    assert result.status_code == 410
    assert calls == []


def test_matrix_is_persisted_per_source_and_rejects_stale_updates(client, monkeypatch):
    from backend.app.api.v1.routes import literature

    pid = create_project(client)["id"]
    complete_discovery(client, pid)
    url = f"/api/v1/projects/{pid}/literature"
    monkeypatch.setattr(literature, "search_all", lambda *args: ([{"doi": "10.1234/matrix", "title": "Solar", "publisher": "Elsevier", "source": "Crossref"}], []))
    data = client.post(url + "/search", json={"query": "solar energy", "version": 0}).json()
    assert data["sources"][0]["publisher"] == "Elsevier"
    payload = {"doi": "10.1234/matrix", "version": data["version"], "method": "Random Forest", "evidence": "Halaman 3"}
    response = client.put(url + "/matrix", json=payload)
    assert response.status_code == 200
    assert client.get(url).json()["sources"][0]["matrix"]["evidence"] == "Halaman 3"
    assert client.put(url + "/matrix", json=payload).status_code == 409
    assert client.put(url + "/matrix", json={**payload, "doi": "10.1234/missing", "version": response.json()["version"]}).status_code == 404


def test_openalex_rate_limit_reports_actionable_message(monkeypatch):
    from datetime import date
    import requests
    from litreview import sources
    def limited(*args, **kwargs):
        response = requests.Response()
        response.status_code = 429
        raise requests.HTTPError(response=response)
    monkeypatch.delenv("OPENALEX_API_KEY", raising=False)
    monkeypatch.setattr(sources, "search_openalex", limited)
    results, warnings = sources.search_all("solar", date(2020,1,1), date(2024,1,1), 10, ["OpenAlex"])
    assert not results and "429" in warnings[0] and "OPENALEX_API_KEY" in warnings[0]
    monkeypatch.setenv("OPENALEX_API_KEY", "secret")
    _, warnings = sources.search_all("solar", date(2020,1,1), date(2024,1,1), 10, ["OpenAlex"])
    assert "kuota" in warnings[0] and "secret" not in warnings[0]


def test_import_reference_with_text_and_duplicate_doi(client):
    pid = create_project(client)["id"]
    complete_discovery(client, pid)
    url = f"/api/v1/projects/{pid}/literature"
    payload = {"version": 0, "doi": "https://doi.org/10.1234/manual", "title": "Solar microgrid research",
               "authors": "Researcher", "text": "Test article content with technical details."}
    result = client.post(url + "/import", json=payload)
    result.raise_for_status()
    source = result.json()["sources"][0]
    assert source["doi"] == "10.1234/manual" and source["user_provided"]
    assert source["uploaded_text"] == payload["text"]
    assert client.post(url + "/import", json=payload).status_code == 409
    updated = client.post(url + "/import", json={**payload, "version": 1, "title": "Updated title"})
    updated.raise_for_status()
    assert len(updated.json()["sources"]) == 1
    assert updated.json()["sources"][0]["number"] == source["number"]
    assert client.post(url + "/import", json={**payload, "version": 2, "doi": "javascript:foo"}).status_code == 422
    assert client.post(url + "/import/extract?filename=doc.txt", content=b"some text").status_code == 422


def test_citation_trail_uses_only_existing_doi_and_handles_rate_limit(client, monkeypatch):
    from backend.app.api.v1.routes import literature

    pid = create_project(client)["id"]
    complete_discovery(client, pid)
    url = f"/api/v1/projects/{pid}/literature"
    client.post(url + "/import", json={"version": 0, "doi": "10.1234/base", "title": "Base paper"}).raise_for_status()
    assert client.get(url + "/citation-trail", params={"doi": "10.9999/other"}).status_code == 422

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"data": [{"citedPaper": {"title": "Earlier study", "year": 2020,
                      "externalIds": {"DOI": "10.1234/previous"}}}]}

    monkeypatch.setattr(literature.requests, "get", lambda *a, **kw: Response())
    result = client.get(url + "/citation-trail", params={"doi": "10.1234/base", "direction": "references"})
    result.raise_for_status()
    assert result.json()["papers"][0]["doi"] == "10.1234/previous"

    def limited(*args, **kwargs):
        response = requests.Response()
        response.status_code = 429
        raise requests.HTTPError(response=response)

    import requests
    monkeypatch.setattr(literature.requests, "get", limited)
    assert client.get(url + "/citation-trail", params={"doi": "10.1234/base"}).status_code == 502


def test_search_cache_scoped_and_failed_results_not_cached(monkeypatch):
    from datetime import date
    from backend.app.api.v1.routes import literature

    literature._search_cache.clear()
    calls = []

    def search(query, start, end, limit, providers):
        calls.append(query)
        return [{"title": "Paper"}], ([] if query != "fail" else ["HTTP 429"])

    monkeypatch.setattr(literature, "search_all", search)
    args = (date(2020, 1, 1), date(2024, 12, 31), 25, ["Crossref"])
    first, _ = literature.cached_search("project-a", "solar", *args)
    first[0]["title"] = "Changed"
    again, _ = literature.cached_search("project-a", "solar", *args)
    assert again[0]["title"] == "Paper" and calls == ["solar"]
    literature.cached_search("project-b", "solar", *args)
    literature.cached_search("project-a", "fail", *args)
    literature.cached_search("project-a", "fail", *args)
    assert calls == ["solar", "solar", "fail", "fail"]
