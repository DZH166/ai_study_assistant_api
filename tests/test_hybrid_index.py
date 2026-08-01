# -*- coding: utf-8 -*-

from pathlib import Path
import tempfile

import numpy as np

from app.rag.hybrid_index import HybridIndex
from app.rag.models import DocumentChunk


def make_chunk(index: int, text: str) -> DocumentChunk:
    return DocumentChunk(str(index), "doc", f"d{index}.md", "md", "测试", f"章节{index}", text, f"d{index}.md", index)


def test_rrf_fuses_bm25_and_vector_results():
    chunks = [
        make_chunk(1, "HTTP 429 表示请求过多"),
        make_chunk(2, "接口限流可以使用指数退避重试"),
        make_chunk(3, "线程是 CPU 调度单位"),
    ]
    vectors = np.asarray([[1, 0], [.8, .2], [0, 1]], dtype="float32")
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    index = HybridIndex(chunks, vectors, "fake", rrf_k=60)
    results, debug = index.search("HTTP 429 如何重试", np.asarray([[1, 0]], dtype="float32"), 3, 2, .1, False, "", 3)
    assert results
    assert results[0].chunk.file_name == "d1.md"
    assert debug["bm25_candidates"]
    assert debug["vector_candidates"]
    assert debug["fused_candidates"]


def test_index_round_trip_with_unicode_path():
    chunks = [make_chunk(1, "中文路径持久化验证")]
    vectors = np.asarray([[1, 0]], dtype="float32")
    index = HybridIndex(chunks, vectors, "fake")
    with tempfile.TemporaryDirectory(prefix="知识库-") as directory:
        root = Path(directory)
        manifest = index.save(root)
        loaded = HybridIndex.load(root)
        assert loaded is not None
        assert loaded.chunks[0].content == "中文路径持久化验证"
        assert manifest["chunk_count"] == 1
