# -*- coding: utf-8 -*-

from dataclasses import replace
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.config import get_settings
from app.llm_client.mock_client import build_mock_tool_final_answer
from app.rag.evaluation import run_retrieval_evaluation
from app.rag.manager import DocumentStatus, KnowledgeBaseManager
from app.rag.models import DocumentChunk, RetrievalResult


def test_delete_keeps_source_when_rebuild_fails(tmp_path: Path):
    upload_dir = tmp_path / "uploads"
    storage_dir = tmp_path / "indexes"
    source = upload_dir / "sample.txt"
    source.parent.mkdir(parents=True)
    source.write_text("需要保留的资料", encoding="utf-8")

    settings = replace(
        get_settings(),
        rag_upload_dir=upload_dir,
        rag_storage_dir=storage_dir,
    )
    manager = KnowledgeBaseManager(settings)
    manager._documents = {
        "doc-1": DocumentStatus(
            document_id="doc-1",
            file_name="sample.txt",
            file_type="txt",
            title="测试资料",
            checksum="checksum",
            source_path=str(source),
            page_count=None,
            ocr_used=False,
        )
    }

    with patch.object(manager, "rebuild", side_effect=RuntimeError("构建失败")):
        with pytest.raises(RuntimeError, match="构建失败"):
            manager.delete("doc-1")

    assert source.exists()
    assert "doc-1" in manager._documents


def test_evaluation_separates_retrieval_and_refusal_metrics(tmp_path: Path):
    dataset = tmp_path / "eval.jsonl"
    cases = [
        {"id": "hit", "question": "命中", "relevant_paths": ["a.md"], "must_refuse": False},
        {"id": "miss", "question": "漏召回", "relevant_paths": ["b.md"], "must_refuse": False},
        {"id": "refuse", "question": "应拒答", "relevant_paths": [], "must_refuse": True},
    ]
    dataset.write_text("\n".join(json.dumps(case, ensure_ascii=False) for case in cases), encoding="utf-8")

    chunk = DocumentChunk("c1", "d1", "a.md", "md", "A", "章节", "命中内容", "a.md", 0)
    result = RetrievalResult(chunk=chunk, final_score=0.8)

    class FakeManager:
        def search(self, question, *, top_k, debug):
            return ([result], {}) if question == "命中" else ([], {"rejection_reason": "无候选"})

        @staticmethod
        def status():
            return {"version": "test-index"}

    with patch("app.rag.evaluation.get_knowledge_base_manager", return_value=FakeManager()):
        report = run_retrieval_evaluation(dataset)

    assert report["positive_case_count"] == 2
    assert report["refusal_case_count"] == 1
    assert report["metrics"]["recall_at_k"] == 0.5
    assert report["metrics"]["mrr"] == 0.5
    assert report["metrics"]["source_hit_rate"] == 0.5
    assert report["metrics"]["refusal_accuracy"] == pytest.approx(2 / 3, abs=0.0001)


def test_mock_knowledge_answer_uses_final_score():
    payload = [{
        "execution_status": "success",
        "result": {
            "tool_name": "search_knowledge_base",
            "retrieved_count": 1,
            "matches": [{
                "title": "测试文档",
                "section": "章节",
                "snippet": "测试内容",
                "final_score": 0.321,
            }],
        },
    }]

    answer = build_mock_tool_final_answer("TOOL_RESULTS_JSON:" + json.dumps(payload, ensure_ascii=False))

    assert "score=0.321" in answer
