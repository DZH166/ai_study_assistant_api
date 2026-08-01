# -*- coding: utf-8 -*-

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from unittest.mock import patch
import os

os.environ["USE_MOCK_LLM"] = "true"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["LLM_MODEL_NAME"] = "mock-chat-model"
os.environ["HF_HUB_OFFLINE"] = "1"

from docx import Document
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.rag.manager import get_knowledge_base_manager, reset_knowledge_base_manager


def test_status_search_evaluation_and_chat():
    get_settings.cache_clear()
    reset_knowledge_base_manager()
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["data"]["knowledge_base"]["ready"] is True

        debug = client.post("/knowledge-base/search/debug", json={"question": "FastAPI 项目应该如何启动？", "top_k": 4})
        assert debug.status_code == 200
        debug_data = debug.json()["data"]
        assert debug_data["status"] == "matched"
        assert debug_data["debug"]["vector_candidates"]
        assert debug_data["debug"]["bm25_candidates"]
        assert debug_data["debug"]["fused_candidates"]

        no_answer = client.post("/knowledge-base/ask", json={"question": "红烧肉应该怎么做？"})
        assert no_answer.status_code == 200
        assert no_answer.json()["data"]["status"] == "no_context"

        evaluation = client.post("/knowledge-base/evaluation/run")
        assert evaluation.status_code == 200
        metrics = evaluation.json()["data"]["metrics"]
        assert metrics["recall_at_k"] >= 0.8
        assert metrics["refusal_accuracy"] >= 0.8

        chat = client.post("/chat", json={"message": "请查询知识库，Tool Calling 的安全边界是什么？"})
        assert chat.status_code == 200
        chat_data = chat.json()["data"]
        assert chat_data["tool_used"] is True
        assert chat_data["tool_results"][0]["tool_name"] == "search_knowledge_base"


def test_docx_upload_duplicate_and_delete():
    document = Document()
    document.add_heading("临时上传验证", level=1)
    document.add_paragraph("这是一份用于验证上传和删除链路的临时 Word 文档。")
    buffer = BytesIO()
    document.save(buffer)
    payload = buffer.getvalue()

    with TestClient(app) as client:
        response = client.post("/knowledge-base/documents/upload", files={"file": ("临时验证.docx", payload, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["status"] == "indexed"
        document_id = data["document"]["document_id"]

        duplicate = client.post("/knowledge-base/documents/upload", files={"file": ("临时验证.docx", payload, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
        assert duplicate.status_code == 200
        assert duplicate.json()["data"]["status"] == "duplicate"

        deleted = client.delete(f"/knowledge-base/documents/{document_id}")
        assert deleted.status_code == 200

        manager = get_knowledge_base_manager()
        protected = next(item for item in manager.list_documents() if item["file_name"] == "rag_basics.md")
        denied = client.delete(f"/knowledge-base/documents/{protected['document_id']}")
        assert denied.status_code == 403
