"""Tests for SQLite FTS5 retrieval over official archived FSSAI clauses."""

from pathlib import Path

from app import db
from app.retrieval import get_source_by_id, resolve_source_references, search_sources, seed_sources


def test_fts5_seed_and_search_official_clauses(tmp_path: Path) -> None:
    conn = db.connect_db(tmp_path / "fts.db")
    try:
        db.init_db(conn)
        seed_sources(conn)
        # Idempotent re-seed
        seed_sources(conn)
        assert conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0] == 4

        results = search_sources(conn, "turnover 1.5 crore")
        assert results
        assert results[0].source_id == "SRC-003"
        assert results[0].effective_date == "2026-04-01"

        perpetual = search_sources(conn, "perpetual validity")
        assert any(r.source_id == "SRC-002" for r in perpetual)

        water = search_sources(conn, "water analysis report")
        assert any(r.source_id == "SRC-001" for r in water)

        # Punctuation safety
        assert isinstance(search_sources(conn, 'turnover "1.5"???'), list)
        assert search_sources(conn, "   ") == []

        ref = get_source_by_id(conn, "SRC-003")
        assert ref is not None
        assert ref.official_url is not None and "fssai.gov.in" in ref.official_url

        resolved = resolve_source_references(conn, ["SRC-003", "SRC-003", "SRC-001"])
        assert [r.source_id for r in resolved] == ["SRC-003", "SRC-001"]
    finally:
        conn.close()
