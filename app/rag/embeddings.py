# -*- coding: utf-8 -*-

"""本地 BGE 向量模型封装。"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

from app.core.config import get_settings
from app.rag.models import DocumentChunk


def _prepare_model_cache() -> Path:
    cache_dir = get_settings().rag_model_cache_dir.resolve()
    cache_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HOME", str(cache_dir))
    return cache_dir


def _resolve_local_model_path(model_name: str, cache_dir: Path) -> Path | None:
    cache_name = "models--" + model_name.replace("/", "--")
    snapshots = cache_dir / "hub" / cache_name / "snapshots"
    if not snapshots.exists():
        return None
    candidates = [path for path in snapshots.iterdir() if path.is_dir() and (path / "modules.json").exists()]
    return sorted(candidates)[-1] if candidates else None


class LocalBgeEmbedder:
    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        cache_dir = _prepare_model_cache()
        model_path = _resolve_local_model_path(model_name, cache_dir)
        self._model = SentenceTransformer(
            str(model_path) if model_path else model_name,
            cache_folder=str(cache_dir),
        )

    def embed_chunks(self, chunks: list[DocumentChunk]) -> np.ndarray:
        if not chunks:
            raise ValueError("不能对空 chunk 列表做向量化。")
        return self._encode([chunk.searchable_text() for chunk in chunks])

    def embed_query(self, query: str) -> np.ndarray:
        if not query.strip():
            raise ValueError("问题不能为空。")
        return self._encode([query])

    def _encode(self, texts: list[str]) -> np.ndarray:
        vectors = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return np.asarray(vectors, dtype="float32")
