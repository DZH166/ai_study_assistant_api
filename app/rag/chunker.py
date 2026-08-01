# -*- coding: utf-8 -*-

"""标题优先、长度兜底的可追溯文本切块。"""

from __future__ import annotations

import re

from app.rag.models import DocumentChunk, SourceDocument, stable_id


HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
PAGE_PATTERN = re.compile(r"^\[第\s*(\d+)\s*页\]$")
SENTENCE_BOUNDARY = re.compile(r"(?<=[。！？；.!?;])\s*|\n+")


def chunk_documents(
    documents: list[SourceDocument],
    chunk_size: int,
    overlap: int,
) -> list[DocumentChunk]:
    chunks: list[DocumentChunk] = []
    for document in documents:
        for section_title, section_text, page_start, page_end in _split_sections(document):
            for content in _split_long_section(section_text, chunk_size, overlap):
                chunk_index = len([chunk for chunk in chunks if chunk.document_id == document.document_id])
                chunks.append(
                    DocumentChunk(
                        chunk_id=stable_id(document.document_id, str(chunk_index), content),
                        document_id=document.document_id,
                        file_name=document.file_name,
                        file_type=document.file_type,
                        document_title=document.title,
                        section_title=section_title,
                        content=content,
                        source_path=document.source_path,
                        chunk_index=chunk_index,
                        page_start=page_start,
                        page_end=page_end,
                    )
                )
    return chunks


def _split_sections(document: SourceDocument) -> list[tuple[str, str, int | None, int | None]]:
    sections: list[tuple[str, str, int | None, int | None]] = []
    heading_path: list[str] = []
    current_lines: list[str] = []
    current_page_start: int | None = None
    current_page_end: int | None = None

    def flush() -> None:
        nonlocal current_lines, current_page_start, current_page_end
        content = "\n".join(current_lines).strip()
        if content:
            section_title = " / ".join(heading_path) if heading_path else document.title
            sections.append((section_title, content, current_page_start, current_page_end))
        current_lines = []
        current_page_start = None
        current_page_end = None

    for line in document.content.splitlines():
        page_match = PAGE_PATTERN.match(line.strip())
        if page_match:
            page = int(page_match.group(1))
            if current_page_start is None:
                current_page_start = page
            current_page_end = page
            continue

        heading_match = HEADING_PATTERN.match(line)
        if heading_match:
            flush()
            level = len(heading_match.group(1))
            title = heading_match.group(2).strip()
            heading_path = heading_path[: level - 1] + [title]
            continue
        current_lines.append(line)
    flush()
    return sections


def _split_long_section(text: str, chunk_size: int, overlap: int) -> list[str]:
    text = text.strip()
    if len(text) <= chunk_size:
        return [text] if text else []

    sentences = [part.strip() for part in SENTENCE_BOUNDARY.split(text) if part.strip()]
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        candidate = f"{current}\n{sentence}".strip() if current else sentence
        if len(candidate) <= chunk_size:
            current = candidate
            continue
        if current:
            chunks.append(current)
            prefix = current[-overlap:] if overlap else ""
            current = f"{prefix}\n{sentence}".strip()
        else:
            chunks.extend(_hard_split(sentence, chunk_size, overlap))
            current = ""
    if current:
        chunks.append(current)
    return chunks


def _hard_split(text: str, chunk_size: int, overlap: int) -> list[str]:
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end])
        if end == len(text):
            break
        start = end - overlap if overlap else end
    return chunks
