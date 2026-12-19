"""Reproducible retrieval evaluation harness for RegIntel."""

from __future__ import annotations

import argparse
import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


def load_dataset(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def percentile_95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return ordered[idx]


def call_search(
    base_url: str,
    tenant_id: str,
    query: str,
    mode: str,
    top_k: int,
) -> tuple[list[str], float]:
    params = urllib.parse.urlencode(
        {
            "tenant_id": tenant_id,
            "q": query,
            "mode": mode,
            "limit": top_k,
        }
    )
    url = f"{base_url.rstrip('/')}/api/search?{params}"
    start = time.perf_counter()
    with urllib.request.urlopen(url, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    items = data.get("results") or data.get("items") or []
    texts = [
        str(item.get("content") or item.get("text") or item.get("snippet") or "")
        for item in items
    ]
    return texts, elapsed_ms


def score_query(texts: list[str], expected_keywords: list[str]) -> tuple[int, float]:
    keywords = [k.lower() for k in expected_keywords]
    for rank, text in enumerate(texts, start=1):
        lower = text.lower()
        if any(k in lower for k in keywords):
            return 1, 1.0 / rank
    return 0, 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description="Run RegIntel retrieval evaluation.")
    parser.add_argument("--base-url", default="https://regintel1.vercel.app")
    parser.add_argument("--tenant-id", default="11111111-1111-1111-1111-111111111111")
    parser.add_argument("--dataset", default="eval/golden_kyc.jsonl")
    parser.add_argument("--modes", default="fts,vector,hybrid")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--output", default="eval/last_run.json")
    args = parser.parse_args()

    dataset = load_dataset(Path(args.dataset))
    modes = [m.strip() for m in args.modes.split(",") if m.strip()]

    summary_rows: list[str] = []
    raw_results: dict[str, list[dict[str, Any]]] = {}

    for mode in modes:
        hits = 0
        mrr_sum = 0.0
        latencies: list[float] = []
        mode_records: list[dict[str, Any]] = []
        errors = 0

        for row in dataset:
            try:
                texts, latency_ms = call_search(
                    args.base_url, args.tenant_id, row["query"], mode, args.top_k
                )
                hit, rr = score_query(texts, row["expected_keywords"])
                hits += hit
                mrr_sum += rr
                latencies.append(latency_ms)
                mode_records.append(
                    {
                        "id": row["id"],
                        "query": row["query"],
                        "hit": bool(hit),
                        "reciprocal_rank": round(rr, 4),
                        "latency_ms": round(latency_ms, 1),
                        "results_count": len(texts),
                    }
                )
            except Exception as exc:  # noqa: BLE001
                errors += 1
                mode_records.append(
                    {
                        "id": row["id"],
                        "query": row["query"],
                        "error": str(exc),
                    }
                )

        n = len(dataset)
        valid_n = n - errors
        recall = (hits / valid_n) if valid_n else 0.0
        mrr = (mrr_sum / valid_n) if valid_n else 0.0
        p95 = percentile_95(latencies)
        note = f"{errors} errors" if errors else f"top_k={args.top_k}"

        summary_rows.append(
            f"| `{mode}` | {valid_n}/{n} | {recall:.2f} | {mrr:.2f} | {p95:.1f} | {note} |"
        )
        raw_results[mode] = mode_records

    Path(args.output).write_text(json.dumps(raw_results, indent=2), encoding="utf-8")

    print("\n| Mode | Queries | Recall@5 | MRR | p95 Latency (ms) | Notes |")
    print("| :--- | :---: | :---: | :---: | :---: | :--- |")
    for r in summary_rows:
        print(r)
    print(f"\nSaved raw results to `{args.output}`")


if __name__ == "__main__":
    main()