#!/usr/bin/env python3
"""
Retrieval Evaluation Harness for RegIntel.

Runs a benchmark comparing FTS, Vector, and Hybrid (RRF k=60) search modes
against a golden RBI KYC evaluation dataset.

Uses deterministic SHAKE-256 embeddings for reproducible CI/CD results.
"""

import json
import time
import uuid
from pathlib import Path
from statistics import mean
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.search.service import search_chunks


def load_golden_dataset(path: Path) -> list[dict[str, Any]]:
    """Load the golden KYC queries dataset."""
    with open(path) as f:
        data = json.load(f)
    return data["queries"]


def run_migrations(superuser_engine):
    """Run alembic migrations using superuser."""
    alembic_ini = Path(__file__).parent.parent / "alembic.ini"
    alembic_cfg = Config(str(alembic_ini))
    url = superuser_engine.url.render_as_string(hide_password=False)
    alembic_cfg.set_main_option("sqlalchemy.url", url)
    with superuser_engine.connect() as conn:
        conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
        conn.commit()
    command.upgrade(alembic_cfg, "head")


def get_test_db_session() -> Session:
    """Create a database session for testing (with migrations)."""
    # Use superuser for migrations
    superuser_url = (
        f"postgresql+psycopg://{settings.postgres_user}:{settings.postgres_password}"
        f"@{settings.postgres_host}:{settings.postgres_port}/regintel_test"
    )
    superuser_engine = create_engine(superuser_url)
    run_migrations(superuser_engine)

    # Grant permissions to RLS user
    with superuser_engine.connect() as conn:
        grant_tables = (
            "GRANT SELECT, INSERT, UPDATE, DELETE "
            "ON ALL TABLES IN SCHEMA public TO regintel_app_rls"
        )
        grant_seqs = (
            "GRANT USAGE, SELECT ON ALL SEQUENCES "
            "IN SCHEMA public TO regintel_app_rls"
        )
        conn.execute(text(grant_tables))
        conn.execute(text(grant_seqs))
        conn.commit()

    # Use RLS user for evaluation
    test_db_url = (
        f"postgresql+psycopg://regintel_app_rls:{settings.postgres_password}"
        f"@{settings.postgres_host}:{settings.postgres_port}/regintel_test"
    )
    engine = create_engine(test_db_url)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return SessionLocal()


def seed_eval_data(db: Session) -> dict[str, Any]:
    """Seed the database with test documents for evaluation.

    Creates documents covering the RBI KYC topics in the golden dataset.
    Returns mapping of section -> chunk_ids for ground truth.
    """
    from app.core.db import set_tenant_context
    from app.documents.models import Chunk, Clause, Document, DocumentVersion

    EVAL_TENANT = uuid.UUID("eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee")
    set_tenant_context(db, EVAL_TENANT)

    # Clear existing eval data
    db.execute(text("DELETE FROM chunks WHERE tenant_id = :tid"), {"tid": EVAL_TENANT})
    db.execute(text("DELETE FROM clauses WHERE tenant_id = :tid"), {"tid": EVAL_TENANT})
    db.execute(text("DELETE FROM document_versions WHERE tenant_id = :tid"), {"tid": EVAL_TENANT})
    db.execute(text("DELETE FROM documents WHERE tenant_id = :tid"), {"tid": EVAL_TENANT})
    db.commit()

    # Create test document with RBI KYC content
    doc = Document(
        id=uuid.uuid4(),
        tenant_id=EVAL_TENANT,
        doc_type="regulation",
        title="RBI KYC Master Direction 2016 (Updated 2024)",
    )
    db.add(doc)
    db.flush()

    version = DocumentVersion(
        id=uuid.uuid4(),
        tenant_id=EVAL_TENANT,
        document_id=doc.id,
        version_no=1,
        content_hash="eval_rbi_kyc_2024",
        storage_key="eval/rbi_kyc_master_direction.pdf",
        status="READY",
    )
    db.add(version)
    db.flush()

    # Map expected sections to clause/chunk content
    sections = {
        "16(a)": {
            "path": "16(a)",
            "text": (
                "Section 16(a) Customer Due Diligence Requirements: "
                "Banks shall verify customer identity using valid documents "
                "and obtain information on the purpose and intended nature "
                "of the business relationship. Enhanced due diligence for "
                "high-risk customers including politically exposed persons."
            ),
        },
        "V-CIP": {
            "path": "V-CIP",
            "text": (
                "V-CIP Video Customer Identification Process: "
                "For individual customers, banks may carry out customer "
                "identification through video-based KYC. The process must "
                "include live video interaction, geotagging, and facial "
                "matching with the photograph on the officially valid document."
            ),
        },
        "3.1.2": {
            "path": "3.1.2",
            "text": (
                "Beneficial Ownership: For legal entities, banks shall identify "
                "the natural persons who ultimately own or control the customer "
                "and/or on whose behalf a transaction is being conducted. "
                "Beneficial owner threshold is 10% for companies and 15% for "
                "partnerships. Banks must verify identity of all beneficial owners."
            ),
        },
        "CKYCR": {
            "path": "CKYCR",
            "text": (
                "Central KYC Registry (CKYCR): All reporting entities shall "
                "upload KYC records to CKYCR within 10 days of onboarding "
                "a new customer. Updates to KYC records must be uploaded "
                "within 5 days. Periodic updates every 2 years for low-risk, "
                "1 year for medium-risk, 6 months for high-risk customers."
            ),
        },
        "3.5": {
            "path": "3.5",
            "text": (
                "Politically Exposed Persons (PEPs): Banks shall apply "
                "enhanced due diligence measures for PEPs, including "
                "obtaining senior management approval, establishing source "
                "of wealth and funds, and conducting enhanced ongoing monitoring. "
                "Family members and close associates of PEPs are also covered."
            ),
        },
        "3.2": {
            "path": "3.2",
            "text": (
                "Non-Face-to-Face Customers: For customers not physically "
                "present, banks shall apply enhanced due diligence including "
                "certified documents, additional verification, and first "
                "payment through KYC-compliant bank account. Video KYC "
                "under V-CIP is permitted for individuals."
            ),
        },
        "3.3": {
            "path": "3.3",
            "text": (
                "Small Accounts: Simplified KYC for small accounts with "
                "aggregate credits not exceeding Rs. 1 lakh per year, "
                "maximum balance Rs. 50,000, and withdrawals/transfers "
                "not exceeding Rs. 10,000 per month. Valid for 12 months "
                "extendable by another 12 months on submitting OVD proof."
            ),
        },
        "4.2": {
            "path": "4.2",
            "text": (
                "Ongoing Monitoring: Banks shall monitor transactions "
                "consistent with customer risk profile. Suspicious Transaction "
                "Reports (STR) must be filed with FIU-IND within 7 days "
                "of detection. Threshold-based alerts for cash transactions "
                "above Rs. 10 lakh and cross-border transactions above "
                "Rs. 5 lakh require enhanced scrutiny."
            ),
        },
        "4.3": {
            "path": "4.3",
            "text": (
                "Record Retention: KYC records must be retained for 5 years "
                "after the business relationship ends. Transaction records "
                "must be retained for 5 years from date of transaction. "
                "STR-related records retained for 5 years from filing date."
            ),
        },
        "3.4": {
            "path": "3.4",
            "text": (
                "Correspondent Banking: Banks shall not enter into "
                "correspondent banking relationships with shell banks. "
                "Must assess AML/CFT controls of respondent bank, "
                "obtain approval from senior management, and document "
                "responsibilities of each institution."
            ),
        },
        "2.1": {
            "path": "2.1",
            "text": (
                "Officially Valid Documents (OVDs): Passport, Driving Licence, "
                "Proof of possession of Aadhaar number, Voter ID card, "
                "Job card issued by NREGA, Letter issued by National Population "
                "Register. For address proof: utility bills, property tax "
                "receipt, bank statement not older than 3 months."
            ),
        },
        "2.2": {
            "path": "2.2",
            "text": (
                "Risk Categorization: Low risk - salary accounts, government "
                "departments, listed companies. Medium risk - proprietorship "
                "firms, partnership firms, trusts. High risk - PEPs, non-resident "
                "customers, high-net-worth individuals, cash-intensive businesses, "
                "NGOs/NPOs, firms with complex ownership structures."
            ),
        },
    }

    section_to_chunks = {}

    for section_id, content in sections.items():
        clause = Clause(
            id=uuid.uuid4(),
            tenant_id=EVAL_TENANT,
            version_id=version.id,
            path=content["path"],
            text=content["text"],
            order_index=len(section_to_chunks) + 1,
        )
        db.add(clause)
        db.flush()

        chunk = Chunk(
            id=uuid.uuid4(),
            tenant_id=EVAL_TENANT,
            version_id=version.id,
            clause_id=clause.id,
            text=content["text"],
            token_count=len(content["text"].split()),
            search_vector=text(
                "to_tsvector('english', '" + content["text"].replace("'", "''") + "')"
            ),
        )
        db.add(chunk)
        db.flush()

        section_to_chunks[section_id] = chunk.id

    db.commit()
    return section_to_chunks


def compute_metrics(
    results: list[dict], expected_chunk_id: uuid.UUID, k_values: list[int]
) -> dict[str, float]:
    """Compute Recall@k and MRR for a single query."""
    metrics = {}

    # Recall@k
    for k in k_values:
        top_k_ids = [r["chunk_id"] for r in results[:k]]
        metrics[f"recall@{k}"] = 1.0 if expected_chunk_id in top_k_ids else 0.0

    # MRR (Mean Reciprocal Rank)
    mrr = 0.0
    for rank, result in enumerate(results, 1):
        if result["chunk_id"] == expected_chunk_id:
            mrr = 1.0 / rank
            break
    metrics["mrr"] = mrr

    return metrics


def run_evaluation():
    """Run the full retrieval evaluation benchmark."""
    print("=" * 80)
    print("RegIntel Retrieval Evaluation Benchmark")
    print("=" * 80)
    print("\nUsing deterministic SHAKE-256 embeddings (local provider) for CI/CD reproducibility")
    print("Note: Semantic embedding models would yield higher recall in production\n")

    # Load golden dataset
    golden_path = Path(__file__).parent / "golden_kyc_queries.json"
    queries = load_golden_dataset(golden_path)

    # Get DB session
    db = get_test_db_session()

    try:
        # Seed evaluation data
        print("Seeding evaluation data...")
        section_to_chunk = seed_eval_data(db)
        print(f"Seeded {len(section_to_chunk)} sections\n")

        # Test modes
        modes = ["fts", "vector", "hybrid"]
        k_values = [3, 5]

        # Store results per mode
        mode_results = {mode: [] for mode in modes}
        mode_latencies = {mode: [] for mode in modes}

        # Run each query across all modes
        for query_data in queries:
            query = query_data["query"]
            expected_section = query_data["expected_section"]
            expected_chunk_id = section_to_chunk.get(expected_section)

            if not expected_chunk_id:
                print(f"WARNING: No chunk for expected section {expected_section}, skipping")
                continue

            for mode in modes:
                latencies = []
                all_results = []

                # Run 3 times and average for latency
                for _ in range(3):
                    start = time.perf_counter()
                    results, total = search_chunks(
                        db=db,
                        tenant_id=uuid.UUID("eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee"),
                        query=query,
                        limit=10,
                        mode=mode,
                    )
                    elapsed = (time.perf_counter() - start) * 1000  # ms
                    latencies.append(elapsed)
                    all_results = results  # Use last run's results

                avg_latency = mean(latencies)
                mode_latencies[mode].append(avg_latency)

                # Compute metrics
                result_dicts = [
                    {"chunk_id": r.chunk_id, "score": r.score, "snippet": r.snippet}
                    for r in all_results
                ]
                metrics = compute_metrics(result_dicts, expected_chunk_id, k_values)
                mode_results[mode].append(metrics)

                print(f"  [{mode}] {query_data['id']}: "
                      f"R@3={metrics['recall@3']:.0f}, R@5={metrics['recall@5']:.0f}, "
                      f"MRR={metrics['mrr']:.3f}, Latency={avg_latency:.1f}ms")

        # Print summary table
        print("\n" + "=" * 80)
        print("BENCHMARK SUMMARY")
        print("=" * 80)

        # Markdown table
        print("\n| Mode | Recall@3 | Recall@5 | MRR | Avg Latency (ms) |")
        print("|------|----------|----------|-----|------------------|")

        for mode in modes:
            if mode_results[mode]:
                avg_recall3 = mean(m["recall@3"] for m in mode_results[mode])
                avg_recall5 = mean(m["recall@5"] for m in mode_results[mode])
                avg_mrr = mean(m["mrr"] for m in mode_results[mode])
                avg_latency = mean(mode_latencies[mode])

                print(f"| {mode:5s} | {avg_recall3:.2%} | {avg_recall5:.2%} | "
                      f"{avg_mrr:.3f} | {avg_latency:.1f} |")
            else:
                print(f"| {mode:5s} | N/A | N/A | N/A | N/A |")

        # Per-query detail table
        print("\n" + "=" * 80)
        print("PER-QUERY DETAILS")
        print("=" * 80)

        header = (
            "| Query ID | Category | Expected | FTS R@3 | FTS R@5 | "
            "Vector R@3 | Vector R@5 | Hybrid R@3 | Hybrid R@5 |"
        )
        print(f"\n{header}")
        print("|----------|----------|----------|---------|---------|------------|------------|------------|------------|")

        for i, query_data in enumerate(queries):
            expected_section = query_data["expected_section"]
            row = f"| {query_data['id']} | {query_data['category']} | {expected_section} |"

            for mode in modes:
                if i < len(mode_results[mode]):
                    m = mode_results[mode][i]
                    row += f" {m['recall@3']:.0f} | {m['recall@5']:.0f} |"
                else:
                    row += " N/A | N/A |"

            print(row)

    finally:
        db.close()


if __name__ == "__main__":
    run_evaluation()