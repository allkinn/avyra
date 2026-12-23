from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any

from .config import DB_PATH


def connect(db_path: str = DB_PATH) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(db_path: str = DB_PATH) -> None:
    with connect(db_path) as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS search_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            profile_json TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            queries_json TEXT NOT NULL,
            sources_json TEXT NOT NULL,
            result_count INTEGER NOT NULL DEFAULT 0,
            error_log TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS papers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doi TEXT UNIQUE,
            title TEXT NOT NULL,
            year INTEGER,
            publication_date TEXT,
            date_filter_uncertain INTEGER NOT NULL DEFAULT 0,
            authors TEXT,
            venue TEXT,
            abstract TEXT,
            url TEXT,
            publication_type TEXT,
            is_retracted INTEGER NOT NULL DEFAULT 0,
            citation_count INTEGER,
            open_access_pdf TEXT,
            sources_json TEXT NOT NULL DEFAULT '[]',
            relevance_score REAL,
            relevance_json TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS run_papers (
            run_id INTEGER NOT NULL,
            paper_id INTEGER NOT NULL,
            query_text TEXT,
            relevance_score REAL,
            relevance_json TEXT,
            PRIMARY KEY (run_id, paper_id),
            FOREIGN KEY (run_id) REFERENCES search_runs(id),
            FOREIGN KEY (paper_id) REFERENCES papers(id)
        );
        CREATE TABLE IF NOT EXISTS paper_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            paper_id INTEGER NOT NULL,
            filepath TEXT NOT NULL,
            uploaded_at TEXT NOT NULL,
            FOREIGN KEY (paper_id) REFERENCES papers(id)
        );
        CREATE TABLE IF NOT EXISTS paper_analyses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            paper_id INTEGER NOT NULL,
            analysis_json TEXT NOT NULL,
            evidence_score REAL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (paper_id) REFERENCES papers(id)
        );
        """)
        # Small in-place migration for databases created by earlier MVP snapshots.
        run_paper_columns = {row[1] for row in conn.execute("PRAGMA table_info(run_papers)").fetchall()}
        if "relevance_score" not in run_paper_columns:
            conn.execute("ALTER TABLE run_papers ADD COLUMN relevance_score REAL")
        if "relevance_json" not in run_paper_columns:
            conn.execute("ALTER TABLE run_papers ADD COLUMN relevance_json TEXT")
        paper_columns = {row[1] for row in conn.execute("PRAGMA table_info(papers)").fetchall()}
        if "publication_date" not in paper_columns:
            conn.execute("ALTER TABLE papers ADD COLUMN publication_date TEXT")
        if "date_filter_uncertain" not in paper_columns:
            conn.execute("ALTER TABLE papers ADD COLUMN date_filter_uncertain INTEGER NOT NULL DEFAULT 0")


def create_run(profile: dict[str, Any], start_date: str, end_date: str, queries: list[str], sources: list[str], db_path: str = DB_PATH) -> int:
    now = datetime.now(timezone.utc).isoformat()
    with connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO search_runs(created_at, profile_json, start_date, end_date, queries_json, sources_json) VALUES(?,?,?,?,?,?)",
            (now, json.dumps(profile, ensure_ascii=False), start_date, end_date, json.dumps(queries, ensure_ascii=False), json.dumps(sources)),
        )
        return int(cur.lastrowid)


def upsert_paper(record: dict[str, Any], run_id: int, query: str, relevance: dict[str, Any], db_path: str = DB_PATH) -> int:
    now = datetime.now(timezone.utc).isoformat()
    doi = (record.get("doi") or "").strip().lower() or None
    title = (record.get("title") or "Untitled record").strip()
    with connect(db_path) as conn:
        row = conn.execute("SELECT id FROM papers WHERE doi = ?", (doi,)).fetchone() if doi else None
        if row is None:
            # Title fallback for records without DOI.
            row = conn.execute("SELECT id FROM papers WHERE lower(title) = lower(?)", (title,)).fetchone()
        fields = (
            doi, title, record.get("year"), record.get("publication_date", ""), int(bool(record.get("date_filter_uncertain"))),
            record.get("authors", ""), record.get("venue", ""), record.get("abstract", ""),
            record.get("url", ""), record.get("publication_type", ""), int(bool(record.get("is_retracted"))),
            record.get("citation_count"), record.get("open_access_pdf", ""),
            json.dumps(record.get("sources", [record.get("source", "")]), ensure_ascii=False),
            relevance.get("relevance_score"), json.dumps(relevance, ensure_ascii=False), now,
        )
        if row:
            paper_id = int(row["id"])
            conn.execute("""
                UPDATE papers SET doi=COALESCE(doi,?), title=?, year=COALESCE(year,?),
                publication_date=CASE WHEN publication_date='' OR publication_date IS NULL THEN ? ELSE publication_date END,
                date_filter_uncertain=MAX(date_filter_uncertain,?),
                authors=CASE WHEN authors='' THEN ? ELSE authors END,
                venue=CASE WHEN venue='' THEN ? ELSE venue END,
                abstract=CASE WHEN abstract='' THEN ? ELSE abstract END,
                url=CASE WHEN url='' THEN ? ELSE url END,
                publication_type=CASE WHEN publication_type='' THEN ? ELSE publication_type END,
                is_retracted=MAX(is_retracted,?), citation_count=MAX(COALESCE(citation_count,0),COALESCE(?,0)),
                open_access_pdf=CASE WHEN open_access_pdf='' THEN ? ELSE open_access_pdf END,
                sources_json=?, relevance_score=MAX(COALESCE(relevance_score,0),COALESCE(?,0)),
                relevance_json=?, updated_at=? WHERE id=?
            """, (*fields[:17], paper_id))
        else:
            cur = conn.execute("""
                INSERT INTO papers(doi,title,year,publication_date,date_filter_uncertain,authors,venue,abstract,url,
                publication_type,is_retracted,citation_count,open_access_pdf,sources_json,relevance_score,relevance_json,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (*fields[:16], now, now))
            paper_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO run_papers(run_id,paper_id,query_text,relevance_score,relevance_json) VALUES(?,?,?,?,?) "
            "ON CONFLICT(run_id,paper_id) DO UPDATE SET query_text=excluded.query_text, "
            "relevance_score=excluded.relevance_score, relevance_json=excluded.relevance_json",
            (run_id, paper_id, query, relevance.get("relevance_score"), json.dumps(relevance, ensure_ascii=False)),
        )
        return paper_id


def get_papers(run_id: int | None = None, db_path: str = DB_PATH) -> list[dict[str, Any]]:
    with connect(db_path) as conn:
        if run_id is None:
            rows = conn.execute("SELECT * FROM papers ORDER BY relevance_score DESC, year DESC").fetchall()
        else:
            rows = conn.execute("""
                SELECT p.*, rp.relevance_score AS _run_relevance_score, rp.relevance_json AS _run_relevance_json
                FROM papers p JOIN run_papers rp ON p.id=rp.paper_id
                WHERE rp.run_id=? ORDER BY rp.relevance_score DESC, p.year DESC
            """, (run_id,)).fetchall()
    output = []
    for row in rows:
        item = dict(row)
        if run_id is not None:
            item["relevance_score"] = item.pop("_run_relevance_score", item.get("relevance_score"))
            item["relevance_json"] = item.pop("_run_relevance_json", item.get("relevance_json"))
        output.append(item)
    return output


def get_runs(db_path: str = DB_PATH) -> list[dict[str, Any]]:
    with connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM search_runs ORDER BY id DESC LIMIT 30").fetchall()
    return [dict(r) for r in rows]


def save_paper_file(paper_id: int, filepath: str, db_path: str = DB_PATH) -> None:
    with connect(db_path) as conn:
        conn.execute("INSERT INTO paper_files(paper_id,filepath,uploaded_at) VALUES(?,?,?)", (paper_id, filepath, datetime.now(timezone.utc).isoformat()))


def latest_paper_file(paper_id: int, db_path: str = DB_PATH) -> str | None:
    with connect(db_path) as conn:
        row = conn.execute("SELECT filepath FROM paper_files WHERE paper_id=? ORDER BY id DESC LIMIT 1", (paper_id,)).fetchone()
    return str(row["filepath"]) if row else None


def save_analysis(paper_id: int, analysis: dict[str, Any], evidence_score: float | None, db_path: str = DB_PATH) -> None:
    with connect(db_path) as conn:
        conn.execute("INSERT INTO paper_analyses(paper_id,analysis_json,evidence_score,created_at) VALUES(?,?,?,?)",
                     (paper_id, json.dumps(analysis, ensure_ascii=False), evidence_score, datetime.now(timezone.utc).isoformat()))


def latest_analysis(paper_id: int, db_path: str = DB_PATH) -> dict[str, Any] | None:
    with connect(db_path) as conn:
        row = conn.execute("SELECT analysis_json,evidence_score FROM paper_analyses WHERE paper_id=? ORDER BY id DESC LIMIT 1", (paper_id,)).fetchone()
    if not row:
        return None
    return {"analysis": json.loads(row["analysis_json"]), "evidence_score": row["evidence_score"]}


def update_run_results(run_id: int, count: int, error_log: str, db_path: str = DB_PATH) -> None:
    with connect(db_path) as conn:
        conn.execute("UPDATE search_runs SET result_count=?, error_log=? WHERE id=?", (count, error_log, run_id))
