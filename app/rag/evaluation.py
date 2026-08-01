# -*- coding: utf-8 -*-

"""可重复运行的知识库检索评估。"""

from __future__ import annotations

import json
from pathlib import Path

from app.rag.manager import get_knowledge_base_manager


DEFAULT_DATASET = Path(__file__).resolve().parents[2] / "data" / "evaluation" / "rag_eval_v1.jsonl"


def run_retrieval_evaluation(dataset_path: Path = DEFAULT_DATASET, top_k: int = 4) -> dict:
    cases = [json.loads(line) for line in dataset_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    manager = get_knowledge_base_manager()
    details = []
    recall_hits = 0
    reciprocal_rank_total = 0.0
    refusal_correct = 0
    source_hits = 0

    for case in cases:
        results, debug = manager.search(case["question"], top_k=top_k, debug=True)
        paths = [Path(result.chunk.source_path).name for result in results]
        expected = set(case.get("relevant_paths", []))
        refused = not results
        correct_refusal = refused == bool(case.get("must_refuse"))
        refusal_correct += int(correct_refusal)

        first_rank = None
        if expected:
            for rank, path in enumerate(paths, start=1):
                if path in expected:
                    first_rank = rank
                    break
            recall_hits += int(first_rank is not None)
            source_hits += int(any(path in expected for path in paths))
            reciprocal_rank_total += 1 / first_rank if first_rank else 0

        details.append({
            "id": case["id"],
            "question": case["question"],
            "expected_paths": sorted(expected),
            "returned_paths": paths,
            "must_refuse": case.get("must_refuse", False),
            "refused": refused,
            "passed": correct_refusal and ((not expected and refused) or first_rank is not None),
            "first_relevant_rank": first_rank,
            "rejection_reason": debug.get("rejection_reason"),
        })

    positive_count = sum(int(bool(case.get("relevant_paths"))) for case in cases)
    refusal_case_count = sum(int(bool(case.get("must_refuse"))) for case in cases)
    total = len(cases)
    status = manager.status()
    return {
        "dataset": dataset_path.name,
        "case_count": total,
        "positive_case_count": positive_count,
        "refusal_case_count": refusal_case_count,
        "index_version": status["version"],
        "metrics": {
            "recall_at_k": round(recall_hits / positive_count, 4) if positive_count else 0.0,
            "mrr": round(reciprocal_rank_total / positive_count, 4) if positive_count else 0.0,
            "source_hit_rate": round(source_hits / positive_count, 4) if positive_count else 0.0,
            "refusal_accuracy": round(refusal_correct / total, 4) if total else 0.0,
            "passed_cases": sum(int(item["passed"]) for item in details),
        },
        "details": details,
    }
