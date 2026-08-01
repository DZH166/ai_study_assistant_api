# -*- coding: utf-8 -*-

"""FAISS、BM25、RRF 与可选 CrossEncoder 重排的持久化混合索引。"""

from __future__ import annotations

from datetime import UTC, datetime
import json
from pathlib import Path
from uuid import uuid4

import faiss
import jieba
import numpy as np
from rank_bm25 import BM25Okapi

from app.core.config import get_settings
from app.rag.models import DocumentChunk, RetrievalResult


def _prepare_jieba_cache() -> None:
    cache_dir = get_settings().rag_jieba_cache_dir.resolve()
    cache_dir.mkdir(parents=True, exist_ok=True)
    jieba.dt.tmp_dir = str(cache_dir)


_prepare_jieba_cache()

STOP_WORDS = {
    "的", "了", "是", "在", "和", "与", "或", "而", "也", "都", "就", "又", "被", "把",
    "请", "问", "什么", "怎么", "怎样", "如何", "为什么", "是否", "应该", "可以", "需要",
    "一个", "一些", "这个", "那个", "哪些", "吗", "呢", "吧", "？", "?", "。", "，", ",",
}


class HybridIndex:
    def __init__(self, chunks: list[DocumentChunk], vectors: np.ndarray, model_name: str, rrf_k: int = 60) -> None:
        if not chunks or len(chunks) != len(vectors):
            raise ValueError("索引需要非空且一一对应的 chunk 与向量。")
        self.chunks = chunks
        self.vectors = np.asarray(vectors, dtype="float32")
        self.model_name = model_name
        self.rrf_k = rrf_k
        self.faiss_index = faiss.IndexFlatIP(self.vectors.shape[1])
        self.faiss_index.add(self.vectors)
        self.tokens = [self._tokenize(chunk.searchable_text()) for chunk in chunks]
        self.bm25 = BM25Okapi(self.tokens)
        self._reranker = None
        self._reranker_error: str | None = None

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        tokens = []
        for token in jieba.lcut(text):
            normalized = token.strip().lower()
            if not normalized or normalized in STOP_WORDS:
                continue
            if len(normalized) == 1 and not normalized.isalnum():
                continue
            tokens.append(normalized)
        return tokens

    def search(
        self,
        query: str,
        query_vector: np.ndarray,
        candidate_k: int,
        final_k: int,
        vector_threshold: float,
        enable_reranker: bool,
        reranker_model: str,
        rerank_top_n: int,
    ) -> tuple[list[RetrievalResult], dict]:
        query_vector = np.asarray(query_vector, dtype="float32")
        vector_scores, vector_indexes = self.faiss_index.search(query_vector, min(candidate_k, len(self.chunks)))
        vector_entries = [(int(index), float(score)) for index, score in zip(vector_indexes[0], vector_scores[0], strict=True) if index >= 0]
        bm25_all = self.bm25.get_scores(self._tokenize(query))
        bm25_order = np.argsort(bm25_all)[::-1][: min(candidate_k, len(self.chunks))]
        bm25_entries = [(int(index), float(bm25_all[index])) for index in bm25_order if bm25_all[index] > 0]

        combined: dict[int, dict] = {}
        for rank, (index, score) in enumerate(vector_entries, start=1):
            combined.setdefault(index, {})["vector_rank"] = rank
            combined[index]["vector_score"] = score
        for rank, (index, score) in enumerate(bm25_entries, start=1):
            combined.setdefault(index, {})["bm25_rank"] = rank
            combined[index]["bm25_score"] = score
        for index, item in combined.items():
            item["rrf_score"] = sum(1 / (self.rrf_k + rank) for rank in (item.get("vector_rank"), item.get("bm25_rank")) if rank)

        ordered = sorted(combined, key=lambda index: combined[index]["rrf_score"], reverse=True)
        reranker_status = "未启用"
        if enable_reranker and ordered:
            rerank_scores, reranker_status = self._rerank(query, ordered[:rerank_top_n], reranker_model)
            for index, score in rerank_scores.items():
                combined[index]["rerank_score"] = score
            reranked_part = sorted(rerank_scores, key=rerank_scores.get, reverse=True)
            ordered = reranked_part + [index for index in ordered if index not in rerank_scores]

        results: list[RetrievalResult] = []
        for index in ordered:
            item = combined[index]
            vector_score = item.get("vector_score")
            bm25_score = item.get("bm25_score")
            if vector_score is not None and vector_score < vector_threshold and bm25_score is None:
                continue
            rerank_score = item.get("rerank_score")
            final_score = rerank_score if rerank_score is not None else item["rrf_score"]
            reason = "重排后入选" if rerank_score is not None else "RRF 融合入选"
            results.append(RetrievalResult(self.chunks[index], final_score, vector_score, bm25_score, item.get("vector_rank"), item.get("bm25_rank"), item["rrf_score"], rerank_score, reason))
            if len(results) >= final_k:
                break

        debug = {
            "vector_candidates": [self._candidate_dict(index, score, rank, "vector") for rank, (index, score) in enumerate(vector_entries, 1)],
            "bm25_candidates": [self._candidate_dict(index, score, rank, "bm25") for rank, (index, score) in enumerate(bm25_entries, 1)],
            "fused_candidates": [
                self._fused_dict(index, combined[index], rank)
                for rank, index in enumerate(ordered, start=1)
            ],
            "reranker_status": reranker_status,
            "rejection_reason": None if results else "没有候选同时满足关键词命中或向量相关性阈值。",
        }
        return results, debug

    def _candidate_dict(self, index: int, score: float, rank: int, kind: str) -> dict:
        chunk = self.chunks[index]
        return {"rank": rank, "score": round(score, 6), "chunk_id": chunk.chunk_id, "title": chunk.document_title, "section": chunk.section_title, "snippet": chunk.content[:160], "kind": kind}

    def _fused_dict(self, index: int, item: dict, rank: int) -> dict:
        chunk = self.chunks[index]
        return {"rank": rank, "chunk_id": chunk.chunk_id, "title": chunk.document_title, "section": chunk.section_title, "snippet": chunk.content[:160], **{key: round(value, 6) if isinstance(value, float) else value for key, value in item.items()}}

    def _rerank(self, query: str, indexes: list[int], model_name: str) -> tuple[dict[int, float], str]:
        try:
            if self._reranker is None:
                from sentence_transformers import CrossEncoder
                self._reranker = CrossEncoder(
                    model_name,
                    cache_folder=str(get_settings().rag_model_cache_dir.resolve()),
                )
            scores = self._reranker.predict([(query, self.chunks[index].searchable_text()) for index in indexes])
            normalized = {
                index: 1 / (1 + np.exp(-float(score)))
                for index, score in zip(indexes, scores, strict=True)
            }
            return normalized, "已启用"
        except Exception as exc:
            self._reranker_error = str(exc)
            return {}, "重排模型不可用，已降级为 RRF"

    def save(self, root: Path) -> dict:
        version = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
        target = root / version
        temporary = root / (".building-" + version)
        root.mkdir(parents=True, exist_ok=True)
        temporary.mkdir(parents=True, exist_ok=False)
        serialized_index = faiss.serialize_index(self.faiss_index)
        (temporary / "index.faiss").write_bytes(serialized_index.tobytes())
        with (temporary / "chunks.jsonl").open("w", encoding="utf-8") as file:
            for chunk in self.chunks:
                file.write(json.dumps(chunk.to_dict(), ensure_ascii=False) + "\n")
        manifest = {"version": version, "created_at": datetime.now(UTC).isoformat(), "model_name": self.model_name, "dimension": int(self.vectors.shape[1]), "chunk_count": len(self.chunks), "rrf_k": self.rrf_k}
        (temporary / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(target)
        active_tmp = root / ".active.tmp"
        active_tmp.write_text(version, encoding="utf-8")
        active_tmp.replace(root / "ACTIVE")
        return manifest

    @classmethod
    def load(cls, root: Path) -> "HybridIndex | None":
        active = root / "ACTIVE"
        if not active.exists():
            return None
        directory = root / active.read_text(encoding="utf-8").strip()
        if not (directory / "index.faiss").exists():
            return None
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        chunks = [DocumentChunk.from_dict(json.loads(line)) for line in (directory / "chunks.jsonl").read_text(encoding="utf-8").splitlines() if line]
        serialized = np.frombuffer((directory / "index.faiss").read_bytes(), dtype="uint8")
        loaded_index = faiss.deserialize_index(serialized)
        vectors = np.vstack([loaded_index.reconstruct(index) for index in range(loaded_index.ntotal)]).astype("float32")
        return cls(chunks, vectors, manifest["model_name"], manifest.get("rrf_k", 60))
