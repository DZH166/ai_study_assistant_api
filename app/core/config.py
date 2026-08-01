# -*- coding: utf-8 -*-

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"
load_dotenv(ENV_FILE)


def _get_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int, minimum: int = 0) -> int:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    try:
        result = int(value)
    except ValueError as exc:
        raise ValueError(f"{name} 必须是整数") from exc
    if result < minimum:
        raise ValueError(f"{name} 不能小于 {minimum}")
    return result


def _get_float(name: str, default: float, minimum: float | None = None) -> float:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    try:
        result = float(value)
    except ValueError as exc:
        raise ValueError(f"{name} 必须是数字") from exc
    if minimum is not None and result < minimum:
        raise ValueError(f"{name} 不能小于 {minimum}")
    return result


@dataclass(frozen=True)
class Settings:
    app_env: str
    use_mock_llm: bool
    enable_mock_fallback: bool
    llm_provider: str
    llm_api_key: str | None
    llm_base_url: str
    llm_model_name: str
    llm_timeout: float
    rag_storage_dir: Path
    rag_upload_dir: Path
    rag_model_cache_dir: Path
    rag_jieba_cache_dir: Path
    rag_embedding_model: str
    rag_chunk_size: int
    rag_chunk_overlap: int
    rag_candidate_k: int
    rag_final_k: int
    rag_vector_threshold: float
    rag_rrf_k: int
    rag_enable_reranker: bool
    rag_reranker_model: str
    rag_rerank_top_n: int
    rag_enable_ocr: bool
    rag_max_upload_mb: int
    rag_max_pdf_pages: int
    rag_max_image_pixels: int

    def safe_dict(self) -> dict:
        return {
            "app_env": self.app_env,
            "use_mock_llm": self.use_mock_llm,
            "enable_mock_fallback": self.enable_mock_fallback,
            "llm_provider": self.llm_provider,
            "llm_base_url": self.llm_base_url,
            "llm_model_name": self.llm_model_name,
            "llm_timeout": self.llm_timeout,
            "has_api_key": bool(self.llm_api_key),
            "knowledge_base": {
                "embedding_model": self.rag_embedding_model,
                "chunk_size": self.rag_chunk_size,
                "candidate_k": self.rag_candidate_k,
                "final_k": self.rag_final_k,
                "reranker_enabled": self.rag_enable_reranker,
                "ocr_enabled": self.rag_enable_ocr,
                "max_upload_mb": self.rag_max_upload_mb,
            },
        }


@lru_cache
def get_settings() -> Settings:
    use_mock_llm = _get_bool("USE_MOCK_LLM", default=True)
    api_key = os.getenv("LLM_API_KEY") or None
    if not use_mock_llm and not api_key:
        raise ValueError("关闭 mock 后必须配置 LLM_API_KEY")

    storage_value = Path(os.getenv("RAG_STORAGE_DIR") or "storage/knowledge_bases")
    upload_value = Path(os.getenv("RAG_UPLOAD_DIR") or "storage/uploads")
    model_cache_value = Path(os.getenv("RAG_MODEL_CACHE_DIR") or os.getenv("HF_HOME") or "~/.cache/huggingface").expanduser()
    jieba_cache_value = Path(os.getenv("JIEBA_CACHE_DIR") or "~/.cache/jieba").expanduser()
    storage_dir = storage_value if storage_value.is_absolute() else PROJECT_ROOT / storage_value
    upload_dir = upload_value if upload_value.is_absolute() else PROJECT_ROOT / upload_value
    model_cache_dir = model_cache_value if model_cache_value.is_absolute() else PROJECT_ROOT / model_cache_value
    jieba_cache_dir = jieba_cache_value if jieba_cache_value.is_absolute() else PROJECT_ROOT / jieba_cache_value
    return Settings(
        app_env=os.getenv("APP_ENV", "dev"),
        use_mock_llm=use_mock_llm,
        enable_mock_fallback=_get_bool("ENABLE_MOCK_FALLBACK", default=False),
        llm_provider=os.getenv("LLM_PROVIDER", "mock"),
        llm_api_key=api_key,
        llm_base_url=os.getenv("LLM_BASE_URL", "https://api.example.com/v1"),
        llm_model_name=os.getenv("LLM_MODEL_NAME", "mock-chat-model"),
        llm_timeout=_get_float("LLM_TIMEOUT", 30, 0.1),
        rag_storage_dir=storage_dir,
        rag_upload_dir=upload_dir,
        rag_model_cache_dir=model_cache_dir,
        rag_jieba_cache_dir=jieba_cache_dir,
        rag_embedding_model=os.getenv("RAG_EMBEDDING_MODEL", "BAAI/bge-small-zh-v1.5"),
        rag_chunk_size=_get_int("RAG_CHUNK_SIZE", 500, 80),
        rag_chunk_overlap=_get_int("RAG_CHUNK_OVERLAP", 80, 0),
        rag_candidate_k=_get_int("RAG_CANDIDATE_K", 20, 1),
        rag_final_k=_get_int("RAG_FINAL_K", 4, 1),
        rag_vector_threshold=_get_float("RAG_VECTOR_THRESHOLD", 0.35, -1),
        rag_rrf_k=_get_int("RAG_RRF_K", 60, 1),
        rag_enable_reranker=_get_bool("RAG_ENABLE_RERANKER", default=False),
        rag_reranker_model=os.getenv("RAG_RERANKER_MODEL", "BAAI/bge-reranker-v2-m3"),
        rag_rerank_top_n=_get_int("RAG_RERANK_TOP_N", 20, 1),
        rag_enable_ocr=_get_bool("RAG_ENABLE_OCR", default=True),
        rag_max_upload_mb=_get_int("RAG_MAX_UPLOAD_MB", 20, 1),
        rag_max_pdf_pages=_get_int("RAG_MAX_PDF_PAGES", 120, 1),
        rag_max_image_pixels=_get_int("RAG_MAX_IMAGE_PIXELS", 30_000_000, 1),
    )
