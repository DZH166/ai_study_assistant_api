# -*- coding: utf-8 -*-

"""知识库管理、问答、调试与评估接口。"""

import logging

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import JSONResponse

from app.llm_client.llm_error_handler import LLMClientError
from app.rag.evaluation import run_retrieval_evaluation
from app.rag.ingestion import DocumentIngestionError
from app.rag.manager import get_knowledge_base_manager
from app.schemas.knowledge_base import KnowledgeBaseAskRequest, KnowledgeBaseAskResponse, SearchDebugRequest
from app.services.knowledge_service import answer_from_knowledge, search_knowledge
from app.utils.response import error_response, success_response


router = APIRouter(prefix="/knowledge-base", tags=["知识库"])
logger = logging.getLogger(__name__)


@router.get("/status")
def knowledge_base_status():
    manager = get_knowledge_base_manager()
    return success_response("知识库状态已获取", manager.status())


@router.get("/documents")
def list_documents():
    manager = get_knowledge_base_manager()
    return success_response("文档列表已获取", {"documents": manager.list_documents()})


@router.post("/documents/upload")
async def upload_document(file: UploadFile = File(...)):
    manager = get_knowledge_base_manager()
    try:
        content = await file.read(manager.settings.rag_max_upload_mb * 1024 * 1024 + 1)
        result = manager.upload(file.filename or "", content)
        return success_response(result["message"], result)
    except DocumentIngestionError as exc:
        return JSONResponse(status_code=422, content=error_response("文档解析失败", "DOCUMENT_INGESTION_FAILED", str(exc)))
    except Exception:
        logger.exception("知识库索引构建失败")
        return JSONResponse(status_code=500, content=error_response("索引构建失败，旧索引仍可使用", "INDEX_BUILD_FAILED"))


@router.delete("/documents/{document_id}")
def delete_document(document_id: str):
    try:
        result = get_knowledge_base_manager().delete(document_id)
        return success_response("文档已删除并重建索引", result)
    except KeyError as exc:
        return JSONResponse(status_code=404, content=error_response("文档不存在", "DOCUMENT_NOT_FOUND", str(exc)))
    except PermissionError as exc:
        return JSONResponse(status_code=403, content=error_response("内置资料不可删除", "DOCUMENT_PROTECTED", str(exc)))


@router.post("/rebuild")
def rebuild_index():
    try:
        manifest = get_knowledge_base_manager().rebuild()
        return success_response("知识库索引已重建", manifest)
    except Exception:
        logger.exception("知识库索引重建失败")
        return JSONResponse(status_code=500, content=error_response("索引重建失败，旧索引仍可使用", "INDEX_BUILD_FAILED"))


@router.post("/ask")
def ask_knowledge_base(payload: KnowledgeBaseAskRequest):
    try:
        result = answer_from_knowledge(payload.question, payload.temperature, payload.top_k, payload.min_score)
    except LLMClientError as exc:
        return JSONResponse(status_code=exc.status_code, content=error_response(exc.message, exc.code, exc.detail))
    response = KnowledgeBaseAskResponse.model_validate(result)
    return success_response("知识库问答完成" if response.status == "answered" else "知识库资料不足", response.model_dump())


@router.post("/search/debug")
def debug_search(payload: SearchDebugRequest):
    result = search_knowledge(payload.question, top_k=payload.top_k, debug=True)
    return success_response("检索过程已完成", result)


@router.post("/evaluation/run")
def run_evaluation():
    try:
        return success_response("评估运行完成", run_retrieval_evaluation())
    except Exception:
        logger.exception("知识库评估运行失败")
        return JSONResponse(status_code=500, content=error_response("评估运行失败", "EVALUATION_FAILED"))
