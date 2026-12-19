"""Unit tests for lightweight RAG citation validation."""

from app.rag.citation_validator import validate_citations


def test_all_citations_valid() -> None:
    answer = "High-risk customers need KYC every 2 years [chunk-1] under V-CIP [chunk-2]."
    result = validate_citations(answer, {"chunk-1", "chunk-2", "chunk-3"})

    assert result["cited_ids"] == ["chunk-1", "chunk-2"]
    assert result["valid_cited_ids"] == ["chunk-1", "chunk-2"]
    assert result["invalid_cited_ids"] == []
    assert result["citation_valid_rate"] == 1.0


def test_mixed_valid_and_hallucinated_citations() -> None:
    answer = "Threshold is 10% [chunk-1] with 10-year audit logs [chunk-999]."
    result = validate_citations(answer, {"chunk-1"})

    assert result["cited_ids"] == ["chunk-1", "chunk-999"]
    assert result["valid_cited_ids"] == ["chunk-1"]
    assert result["invalid_cited_ids"] == ["chunk-999"]
    assert result["citation_valid_rate"] == 0.5


def test_zero_citations_returns_none_rate() -> None:
    answer = "Periodic KYC updation applies to all regulated entities."
    result = validate_citations(answer, {"chunk-1", "chunk-2"})

    assert result["cited_ids"] == []
    assert result["valid_cited_ids"] == []
    assert result["invalid_cited_ids"] == []
    assert result["citation_valid_rate"] is None