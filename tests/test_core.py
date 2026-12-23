from datetime import date

from litreview.config import default_date_window
from litreview.scoring import calculate_evidence_score, score_relevance, verify_evidence_quotes
from litreview.sources import adapt_query_for_plain_search, deduplicate_papers, normalize_doi


def test_normalize_doi():
    assert normalize_doi("https://doi.org/10.1234/ABC.") == "10.1234/abc"
    assert normalize_doi("doi: 10.1234/ABC") == "10.1234/abc"


def test_date_window_is_rolling_five_years():
    start, end = default_date_window(date(2026, 12, 21))
    assert start == date(2021, 12, 21)
    assert end == date(2026, 12, 21)


def test_dedupe_by_doi_and_title():
    rows = [
        {"title": "A Study on DC Microgrids", "doi": "10.1/a", "source": "OpenAlex"},
        {"title": "A Study on DC Microgrids", "doi": "https://doi.org/10.1/a", "source": "Crossref"},
        {"title": "Another study", "doi": "", "source": "OpenAlex"},
        {"title": "Another study", "doi": "", "source": "Crossref"},
    ]
    unique = deduplicate_papers(rows)
    assert len(unique) == 2
    assert set(unique[0]["sources"]) | set(unique[1]["sources"]) >= {"OpenAlex", "Crossref"}


def test_relevance_returns_explanations():
    paper = {"title": "Isolation Forest for DC Microgrid Anomaly Detection", "abstract": "This paper studies unsupervised anomaly detection in DC microgrid systems.", "year": 2025}
    profile = {"keywords": ["isolation forest", "anomaly detection", "dc microgrid"], "methods": ["isolation forest"], "object": "DC microgrid", "variables": ["voltage"], "clusters": []}
    result = score_relevance(paper, profile, date(2026, 12, 21))
    assert result["relevance_score"] > 0
    assert "topic" in result["relevance_components"]
    assert result["relevance_explanations"]["topic"]


def test_evidence_requires_verified_page_quote():
    pages = [{"page": 4, "text": "The experiment was validated using a hardware testbed with three load profiles."}]
    analysis = {"dimensions": [
        {"key": "experimental_design", "score": 80, "evidence": [{"page": 4, "quote": "validated using a hardware testbed"}]},
        {"key": "experimental_validation", "score": 75, "evidence": [{"page": 4, "quote": "validated using a hardware testbed"}]},
        {"key": "method_clarity", "score": 70, "evidence": [{"page": 4, "quote": "with three load profiles"}]},
        {"key": "reproducibility", "score": 65, "evidence": []},
    ]}
    verified = verify_evidence_quotes(analysis, pages)
    assert verified["dimensions"][0]["evidence_verified"] is True
    assert verified["dimensions"][2]["evidence_verified"] is True
    assert calculate_evidence_score(verified) is not None
    verified["dimensions"][2]["evidence_verified"] = False
    assert calculate_evidence_score(verified) is None


def test_database_insert_and_read(tmp_path):
    from litreview.db import create_run, get_papers, init_db, upsert_paper

    db_path = str(tmp_path / "test.db")
    init_db(db_path)
    run_id = create_run({"topic": "DC microgrid"}, "2021-12-21", "2026-12-21", ["dc microgrid"], ["OpenAlex"], db_path)
    paper = {
        "title": "DC Microgrid Fault Diagnosis", "doi": "10.1234/test", "year": 2025,
        "authors": "A. Author", "venue": "Test Journal", "abstract": "Fault diagnosis for DC microgrids",
        "url": "https://doi.org/10.1234/test", "publication_type": "article", "source": "OpenAlex",
        "sources": ["OpenAlex"], "is_retracted": False, "citation_count": 2,
    }
    upsert_paper(paper, run_id, "dc microgrid", {"relevance_score": 80, "relevance_components": {}}, db_path)
    rows = get_papers(run_id, db_path)
    assert len(rows) == 1
    assert rows[0]["title"] == "DC Microgrid Fault Diagnosis"
    assert rows[0]["relevance_score"] == 80


def test_run_specific_relevance_is_not_overwritten_by_other_runs(tmp_path):
    from litreview.db import create_run, get_papers, init_db, upsert_paper

    db_path = str(tmp_path / "runs.db")
    init_db(db_path)
    run_a = create_run({"topic": "A"}, "2021-01-01", "2026-01-01", ["A"], ["OpenAlex"], db_path)
    run_b = create_run({"topic": "B"}, "2021-01-01", "2026-01-01", ["B"], ["Crossref"], db_path)
    paper = {"title": "Shared article", "doi": "10.1234/shared", "year": 2025, "sources": ["OpenAlex"]}
    upsert_paper(paper, run_a, "query A", {"relevance_score": 90, "relevance_components": {}}, db_path)
    upsert_paper(paper, run_b, "query B", {"relevance_score": 40, "relevance_components": {}}, db_path)
    assert get_papers(run_a, db_path)[0]["relevance_score"] == 90
    assert get_papers(run_b, db_path)[0]["relevance_score"] == 40


def test_boolean_query_is_simplified_for_plain_search_apis():
    query = adapt_query_for_plain_search('"dc microgrid" AND "load-shedding"')
    assert query == "dc microgrid load shedding"
    assert "AND" not in query
