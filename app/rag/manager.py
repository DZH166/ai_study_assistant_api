# -*- coding: utf-8 -*-

"""知识库生命周期管理：上传、解析、构建、持久化、检索和删除。"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import shutil
from threading import RLock

from app.core.config import Settings, get_settings
from app.rag.chunker import chunk_documents
from app.rag.embeddings import LocalBgeEmbedder
from app.rag.hybrid_index import HybridIndex
from app.rag.ingestion import SUPPORTED_EXTENSIONS, DocumentIngestionError, ingest_file, save_upload
from app.rag.models import RetrievalResult, SourceDocument


@dataclass(frozen=True)
class DocumentStatus:
    document_id: str
    file_name: str
    file_type: str
    title: str
    checksum: str
    source_path: str
    page_count: int | None
    ocr_used: bool
    status: str = "已索引"

    def to_dict(self, public: bool = False) -> dict:
        value = asdict(self)
        if public:
            value.pop("source_path", None)
            value.pop("checksum", None)
        return value


class KnowledgeBaseManager:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._lock = RLock()
        self._embedder: LocalBgeEmbedder | None = None
        self._index = HybridIndex.load(self.settings.rag_storage_dir.resolve())
        self._documents = self._load_document_manifest()
        self._last_error: str | None = None

    @property
    def embedder(self) -> LocalBgeEmbedder:
        if self._embedder is None:
            self._embedder = LocalBgeEmbedder(self.settings.rag_embedding_model)
        return self._embedder

    def status(self) -> dict:
        active_file = self.settings.rag_storage_dir.resolve() / "ACTIVE"
        version = active_file.read_text(encoding="utf-8").strip() if active_file.exists() else None
        return {
            "ready": self._index is not None,
            "version": version,
            "document_count": len(self._documents),
            "chunk_count": len(self._index.chunks) if self._index else 0,
            "embedding_model": self.settings.rag_embedding_model,
            "reranker_enabled": self.settings.rag_enable_reranker,
            "reranker_model": self.settings.rag_reranker_model,
            "ocr_enabled": self.settings.rag_enable_ocr,
            "last_error": "部分文档解析失败。" if self._last_error else None,
            "storage_drive": self.settings.rag_storage_dir.resolve().drive,
            "upload_drive": self.settings.rag_upload_dir.resolve().drive,
        }

    def list_documents(self, public: bool = True) -> list[dict]:
        raw_dir = (Path(__file__).resolve().parents[2] / "data" / "raw").resolve()
        documents = []
        for document in sorted(self._documents.values(), key=lambda item: item.file_name):
            value = document.to_dict(public=public)
            if public:
                source = Path(document.source_path).resolve()
                value["protected"] = source == raw_dir or raw_dir in source.parents
            documents.append(value)
        return documents

    def upload(self, file_name: str, content: bytes) -> dict:
        with self._lock:
            path = save_upload(file_name, content, self.settings)
            try:
                document = ingest_file(path, self.settings)
                if document.document_id in self._documents:
                    return {"status": "duplicate", "message": "相同内容的文档已经存在。", "document": self._documents[document.document_id].to_dict(public=True)}
                manifest = self.rebuild(extra_documents=[document])
                return {"status": "indexed", "message": "文档已解析并建立索引。", "document": self._documents[document.document_id].to_dict(public=True), "index": manifest}
            except Exception:
                if path.exists() and not any(item.source_path == str(path) for item in self._documents.values()):
                    path.unlink(missing_ok=True)
                raise

    def delete(self, document_id: str) -> dict:
        with self._lock:
            document = self._documents.get(document_id)
            if document is None:
                raise KeyError("文档不存在。")
            raw_dir = (Path(__file__).resolve().parents[2] / "data" / "raw").resolve()
            path = Path(document.source_path).resolve()
            if raw_dir in path.parents:
                raise PermissionError("内置示例资料不可删除，可以删除自己上传的资料。")
            manifest = self.rebuild(excluded_ids={document_id})
            path.unlink(missing_ok=True)
            if path.parent.exists() and not any(path.parent.iterdir()):
                path.parent.rmdir()
            self._prune_index_versions()
            return {"status": "deleted", "document_id": document_id, "index": manifest}

    def rebuild(self, extra_documents: list[SourceDocument] | None = None, excluded_ids: set[str] | None = None) -> dict:
        with self._lock:
            excluded_ids = excluded_ids or set()
            documents = [document for document in self._scan_documents() if document.document_id not in excluded_ids]
            known_ids = {document.document_id for document in documents}
            for document in extra_documents or []:
                if document.document_id not in known_ids and document.document_id not in excluded_ids:
                    documents.append(document)
            if not documents:
                self._index = None
                self._documents = {}
                self._save_document_manifest()
                return {"version": None, "document_count": 0, "chunk_count": 0}

            chunks = chunk_documents(documents, self.settings.rag_chunk_size, self.settings.rag_chunk_overlap)
            if not chunks:
                raise RuntimeError("文档已解析，但没有生成可检索文本块。")
            vectors = self.embedder.embed_chunks(chunks)
            new_index = HybridIndex(chunks, vectors, self.settings.rag_embedding_model, self.settings.rag_rrf_k)
            manifest = new_index.save(self.settings.rag_storage_dir.resolve())
            self._index = new_index
            self._documents = {document.document_id: self._status_from_document(document) for document in documents}
            self._save_document_manifest()
            self._last_error = None
            return {**manifest, "document_count": len(documents)}

    def search(self, question: str, *, top_k: int | None = None, min_score: float | None = None, debug: bool = False) -> tuple[list[RetrievalResult], dict]:
        if self._index is None:
            return [], {"rejection_reason": "知识库尚未建立索引。", "reranker_status": "未运行", "vector_candidates": [], "bm25_candidates": [], "fused_candidates": []}
        query_vector = self.embedder.embed_query(question)
        results, details = self._index.search(
            question,
            query_vector,
            candidate_k=self.settings.rag_candidate_k,
            final_k=top_k or self.settings.rag_final_k,
            vector_threshold=self.settings.rag_vector_threshold if min_score is None else min_score,
            enable_reranker=self.settings.rag_enable_reranker,
            reranker_model=self.settings.rag_reranker_model,
            rerank_top_n=self.settings.rag_rerank_top_n,
        )
        return results, details if debug else {"reranker_status": details["reranker_status"], "rejection_reason": details["rejection_reason"]}

    def _scan_documents(self) -> list[SourceDocument]:
        documents: list[SourceDocument] = []
        paths = []
        raw_dir = Path(__file__).resolve().parents[2] / "data" / "raw"
        if raw_dir.exists():
            paths.extend(path for path in raw_dir.iterdir() if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS)
        upload_dir = self.settings.rag_upload_dir.resolve()
        if upload_dir.exists():
            paths.extend(path for path in upload_dir.rglob("*") if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS)
        errors = []
        for path in sorted(set(paths)):
            try:
                documents.append(ingest_file(path, self.settings))
            except Exception as exc:
                errors.append(f"{path.name}: {exc}")
        self._last_error = "；".join(errors) if errors else None
        return documents

    @staticmethod
    def _status_from_document(document: SourceDocument) -> DocumentStatus:
        return DocumentStatus(document.document_id, document.file_name, document.file_type, document.title, document.checksum, document.source_path, document.page_count, document.ocr_used)

    def _prune_index_versions(self, keep: int = 1) -> None:
        root = self.settings.rag_storage_dir.resolve()
        active_file = root / "ACTIVE"
        if not active_file.exists():
            return
        active_version = active_file.read_text(encoding="utf-8").strip()
        versions = sorted(
            (
                path
                for path in root.iterdir()
                if path.is_dir() and not path.name.startswith(".building-")
            ),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        protected = {active_version}
        previous_versions = [path.name for path in versions if path.name != active_version]
        protected.update(previous_versions[: max(keep - 1, 0)])
        for path in versions:
            if path.name not in protected:
                shutil.rmtree(path, ignore_errors=False)

    def _manifest_path(self) -> Path:
        return self.settings.rag_storage_dir.resolve() / "documents.json"

    def _save_document_manifest(self) -> None:
        path = self._manifest_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.list_documents(public=False), ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(path)

    def _load_document_manifest(self) -> dict[str, DocumentStatus]:
        path = self._manifest_path()
        if not path.exists():
            return {}
        try:
            values = json.loads(path.read_text(encoding="utf-8"))
            return {value["document_id"]: DocumentStatus(**value) for value in values}
        except Exception:
            return {}


_manager: KnowledgeBaseManager | None = None


def get_knowledge_base_manager() -> KnowledgeBaseManager:
    global _manager
    if _manager is None:
        _manager = KnowledgeBaseManager()
    return _manager


def reset_knowledge_base_manager() -> None:
    global _manager
    _manager = None
