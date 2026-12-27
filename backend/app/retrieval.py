"""SQLite FTS5 retrieval over archived official FSSAI clauses only."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.models import SourceReference

# Curated verbatim/summary snippets strictly from the 4 archived official FSSAI PDFs
# in data/sources/ (Phase 0.2). No private compliance sites are indexed.
OFFICIAL_CLAUSES: list[dict[str, str]] = [
    {
        "id": "SRC-003",
        "title": "FSSAI Order: Implementation of revised turnover threshold (13 March 2026)",
        "official_url": "https://www.fssai.gov.in/upload/advisories/2026/03/69b4054bb6cd6Order%20dated%2013thMarch2026_Revised%20Turnover%20threshold.pdf",
        "effective_date": "2026-04-01",
        "clause": "Para 3, 4 & 5 (EN p.1 / HI p.3)",
        "text": (
            "Registration: Turnover up to Rs. 1.5 crore. "
            "State License: Turnover above Rs. 1.5 crore and up to Rs. 50 crore. "
            "Central License: Turnover above 50 Cr. "
            "This supersedes all other earlier orders and regulations with respect to turnover thresholds "
            "or criteria specified under FSS (Licensing and Registration of Food Businesses) Regulations, 2011 "
            "for categorisation of Food Businesses. Effective from 01.04.2026."
        ),
    },
    {
        "id": "SRC-002",
        "title": "FSS (Licensing and Registration of Food Businesses) Amendment Regulations, 2026",
        "official_url": "https://fssai.gov.in/docs/food-law/regulations/amendments/licensing-registration/1_Notification%20dt%2010_03_2026.pdf",
        "effective_date": "2026-03-11",
        "clause": "Reg 2 (1.2.1(4)), Reg 3(a)(ii) (2.1.1(7)-(8)), Reg 3(b) (2.1.2(6)), Reg 3(c) (2.1.7), Reg 3(d) (2.1.17)",
        "text": (
            "Redefines Petty Food Business Operator; street food vendors, hawkers, food trucks, carts "
            "registered under Street Vendors Act 2014 are deemed registered under FSS Act 2006 subject to "
            "Schedule 4 hygiene. Empowers Food Authority to specify turnover thresholds and eligibility criteria. "
            "Perpetual validity: license/registration remains valid unless suspended, cancelled, or surrendered; "
            "deemed suspension on unpaid annual fee or missed return; 30-day written surrender on closure (no refund). "
            "Dynamic risk-based inspection and third-party food safety audits."
        ),
    },
    {
        "id": "SRC-004",
        "title": "FSSAI FAQs on Licensing and Registration Amendment Regulations, 2026 (27 March 2026)",
        "official_url": "https://fssai.gov.in/upload/advisories/2026/03/69c6a23234827order_27032026.pdf",
        "effective_date": "2026-03-27",
        "clause": "Annexure-1 Q1-Q16",
        "text": (
            "Revised turnover thresholds effective 01 April 2026 for new applications. "
            "Q3: There is no change in the jurisdiction of Licensing/Registering Authorities. "
            "Q4-Q7: Perpetual validity, multi-year fee option, fee adjustment, no fee for migration. "
            "Q8: Street Vendors Act 2014 deemed registration with Schedule 4 hygiene. "
            "Q10-Q11: No change in licence number; automatic backend migration on self-declaration. "
            "Q15: High-risk food businesses (dairy, meat, packaged drinking water, infant food, fishery) "
            "must continue compliance with hygiene, safety, and testing requirements."
        ),
    },
    {
        "id": "SRC-001",
        "title": "FSS (Licensing and Registration of Food Businesses) Regulations, 2011 (Compendium v2, 09.11.2017)",
        "official_url": "https://www.fssai.gov.in/upload/uploadfiles/files/Compendium_Licensing_Regulations_04_08_2021.pdf",
        "effective_date": "2011-08-05",
        "clause": "Reg 2.1.1 (p.3), Schedule 1 Items I-X (p.10), Schedule 2 Annexure-2 (p.20)",
        "text": (
            "Schedule 1 Central Licensing categories: I. Dairy > 50,000 L/day or 2500 MT/annum milk solids; "
            "II. Vegetable oil > 2 MT/day; III. Slaughterhouses; IV. Meat > 500 kg/day or 150 MT/annum; "
            "V. General food processing > 2 MT/day except grains, cereals and pulses milling units; "
            "VI. 100% Export Oriented Units; VII. All Importers for commercial use; "
            "VIII. Novel/unestablished safety foods; IX. FBO operating in two or more states; "
            "X. Catering under Central government agencies. "
            "Schedule 2 Annexure-2 lists 18 documents for Form B State/Central license including blueprint, "
            "machinery list, water analysis report, premises proof, constitution proof, and FSMS plan."
        ),
    },
]


def seed_sources(conn: sqlite3.Connection) -> None:
    """Populate sources and FTS5 index idempotently."""
    existing_count = conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
    if existing_count > 0:
        return
    for item in OFFICIAL_CLAUSES:
        conn.execute(
            """
            INSERT OR IGNORE INTO sources (id, title, official_url, effective_date, clause, text)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                item["id"],
                item["title"],
                item["official_url"],
                item["effective_date"],
                item["clause"],
                item["text"],
            ),
        )
        conn.execute(
            "INSERT INTO sources_fts (source_id, title, clause, text) VALUES (?, ?, ?, ?)",
            (item["id"], item["title"], item["clause"], item["text"]),
        )
    conn.commit()


def get_source_by_id(conn: sqlite3.Connection, source_id: str) -> SourceReference | None:
    row = conn.execute(
        "SELECT id, title, official_url, effective_date, clause, text FROM sources WHERE id = ?",
        (source_id,),
    ).fetchone()
    if not row:
        return None
    return SourceReference(
        source_id=row["id"],
        title=row["title"],
        official_url=row["official_url"],
        effective_date=row["effective_date"],
        clause=row["clause"],
        text=row["text"],
    )


def search_sources(conn: sqlite3.Connection, query: str, limit: int = 5) -> list[SourceReference]:
    """Run parameterized FTS5 search over indexed official clauses."""
    cleaned = query.strip()
    if not cleaned:
        return []
    # Quote individual tokens to prevent FTS5 syntax errors on user punctuation.
    tokens = [tok.replace('"', "") for tok in cleaned.split() if tok.strip()]
    if not tokens:
        return []
    fts_query = " OR ".join(f'"{t}"' for t in tokens)
    rows = conn.execute(
        """
        SELECT s.id, s.title, s.official_url, s.effective_date, s.clause, s.text
        FROM sources_fts f
        JOIN sources s ON s.id = f.source_id
        WHERE sources_fts MATCH ?
        ORDER BY bm25(sources_fts)
        LIMIT ?
        """,
        (fts_query, limit),
    ).fetchall()
    return [
        SourceReference(
            source_id=row["id"],
            title=row["title"],
            official_url=row["official_url"],
            effective_date=row["effective_date"],
            clause=row["clause"],
            text=row["text"],
        )
        for row in rows
    ]


def resolve_source_references(
    conn: sqlite3.Connection,
    source_ids: list[str],
) -> list[SourceReference]:
    refs: list[SourceReference] = []
    seen: set[str] = set()
    for sid in source_ids:
        if sid in seen:
            continue
        seen.add(sid)
        found = get_source_by_id(conn, sid)
        if found is not None:
            refs.append(found)
    return refs
