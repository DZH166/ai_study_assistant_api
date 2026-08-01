# -*- coding: utf-8 -*-

"""知识库接口数据结构。"""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, field_validator


class KnowledgeBaseAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=4, ge=1, le=10)
    min_score: float | None = Field(default=None, ge=-1.0, le=1.0)
    temperature: float = Field(default=0.2, ge=0, le=2)

    @field_validator("question")
    @classmethod
    def reject_blank_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("问题不能为空。")
        return value


class SearchDebugRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=4, ge=1, le=20)


class SourceItem(BaseModel):
    chunk_id: str
    title: str
    section: str
    path: str
    file_name: str
    page_start: int | None = None
    page_end: int | None = None
    snippet: str
    final_score: float
    vector_score: float | None = None
    bm25_score: float | None = None
    vector_rank: int | None = None
    bm25_rank: int | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None
    selected_reason: str


class KnowledgeBaseAskResponse(BaseModel):
    answer: str
    sources: list[SourceItem]
    retrieved_count: int = Field(ge=0)
    status: Literal["answered", "no_context"]
    model: str | None = None
    usage: dict = Field(default_factory=dict)
    rejection_reason: str | None = None
