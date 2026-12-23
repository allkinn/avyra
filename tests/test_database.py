from __future__ import annotations

import sqlite3

from litreview.db import connect, init_db


def test_database_enables_foreign_keys_and_wal(tmp_path) -> None:
    db_path = str(tmp_path / "avyra-test.db")
    init_db(db_path)
    with connect(db_path) as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"


def test_database_rejects_orphan_run_paper_link(tmp_path) -> None:
    db_path = str(tmp_path / "avyra-fk-test.db")
    init_db(db_path)
    with connect(db_path) as connection:
        try:
            connection.execute(
                "INSERT INTO run_papers(run_id, paper_id, query_text) VALUES(999, 999, 'orphan')"
            )
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError("SQLite foreign-key constraint did not reject orphan records")
