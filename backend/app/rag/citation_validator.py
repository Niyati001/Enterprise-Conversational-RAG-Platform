"""Lightweight citation validation for RAG answers."""

from __future__ import annotations

import re
from typing import Any

# Matches [chunk_id],, or
_CITATION_PATTERN = re.compile(
    r"\[(?:cite|source)?\s*:?\s*([A-Za-z0-9_\-:.]+)\]",
    re.IGNORECASE,
)


def extract_cited_ids(answer: str) -> list[str]:
    """Extract unique cited IDs from an answer string while preserving order."""
    seen: set[str] = set()
    ordered: list[str] = []
    for match in _CITATION_PATTERN.finditer(answer):
        cid = match.group(1).strip()
        if cid and cid not in seen:
            seen.add(cid)
            ordered.append(cid)
    return ordered


def validate_citations(
    answer: str,
    retrieved_chunk_ids: set[str],
) -> dict[str, Any]:
    """Validate that cited IDs in `answer` exist in `retrieved_chunk_ids`.

    Returns:
        dict with cited_ids, valid_cited_ids, invalid_cited_ids,
        and citation_valid_rate (None when no citations are present).
    """
    cited_ids = extract_cited_ids(answer)
    valid_cited_ids = [cid for cid in cited_ids if cid in retrieved_chunk_ids]
    invalid_cited_ids = [cid for cid in cited_ids if cid not in retrieved_chunk_ids]

    citation_valid_rate: float | None = (
        round(len(valid_cited_ids) / len(cited_ids), 4) if cited_ids else None
    )

    return {
        "cited_ids": cited_ids,
        "valid_cited_ids": valid_cited_ids,
        "invalid_cited_ids": invalid_cited_ids,
        "citation_valid_rate": citation_valid_rate,
    }