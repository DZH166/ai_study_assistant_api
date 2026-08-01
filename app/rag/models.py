# -*- coding: utf-8 -*-

"""知识库文档、文本块与检索结果的数据契约。"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256


@dataclass(frozen=True)
class SourceDocument:
    document_id: str
    file_name: str
    file_type: str
    content: str
    title: str
    source_path: str
    checksum: str
    page_count: int | None = None
    ocr_used: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class DocumentChunk:
    chunk_id: str
    document_id: str
    file_name: str
    file_type: str
    document_title: str
    section_title: str
    content: str
    source_path: str
    chunk_index: int
    page_start: int | None = None
    page_end: int | None = None

    def searchable_text(self) -> str:
        return f"{self.document_title}\n{self.section_title}\n{self.file_name}\n{self.content}"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict) -> "DocumentChunk":
        return cls(**value)


@dataclass(frozen=True)
class RetrievalResult:
    chunk: DocumentChunk
    final_score: float
    vector_score: float | None = None
    bm25_score: float | None = None
    vector_rank: int | None = None
    bm25_rank: int | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None
    selected_reason: str = "混合检索命中"

    def to_dict(self) -> dict:
        return {
            "chunk_id": self.chunk.chunk_id,
            "title": self.chunk.document_title,
            "section": self.chunk.section_title,
            "path": self.chunk.file_name,
            "file_name": self.chunk.file_name,
            "page_start": self.chunk.page_start,
            "page_end": self.chunk.page_end,
            "snippet": self.chunk.content[:220],
            "final_score": round(self.final_score, 6),
            "vector_score": None if self.vector_score is None else round(self.vector_score, 6),
            "bm25_score": None if self.bm25_score is None else round(self.bm25_score, 6),
            "vector_rank": self.vector_rank,
            "bm25_rank": self.bm25_rank,
            "rrf_score": None if self.rrf_score is None else round(self.rrf_score, 6),
            "rerank_score": None if self.rerank_score is None else round(self.rerank_score, 6),
            "selected_reason": self.selected_reason,
        }


def stable_id(*values: str) -> str:
    return sha256(":".join(values).encode("utf-8")).hexdigest()[:16]
