# -*- coding: utf-8 -*-

"""安全保存并解析 Markdown、TXT、DOCX、PDF 与图片资料。"""

from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import shutil
import unicodedata

import pypdfium2 as pdfium
from docx import Document
from PIL import Image

from app.core.config import Settings
from app.rag.models import SourceDocument, stable_id

try:
    from rapidocr_onnxruntime import RapidOCR
except ImportError:  # 在 OCR 依赖未安装或模型未就绪时保持可用错误信息
    RapidOCR = None


SUPPORTED_EXTENSIONS = {".md", ".txt", ".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
PDF_TEXT_MINIMUM = 24


class DocumentIngestionError(ValueError):
    """上传文件不符合安全规则或无法解析。"""


def sanitize_file_name(file_name: str) -> str:
    normalized = unicodedata.normalize("NFKC", file_name or "")
    name = Path(normalized).name
    safe = re.sub(r"[^\w.\-()\[\] \u4e00-\u9fff]+", "_", name).strip(" ._")
    if not safe:
        raise DocumentIngestionError("文件名为空或包含不支持的字符。")
    return safe[:120]


def validate_upload(file_name: str, content: bytes, settings: Settings) -> str:
    safe_name = sanitize_file_name(file_name)
    suffix = Path(safe_name).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise DocumentIngestionError("仅支持 Markdown、TXT、PDF、DOCX、PNG、JPG、JPEG、WEBP；旧版 DOC 请先另存为 DOCX。")
    if not content:
        raise DocumentIngestionError("上传文件为空。")
    if len(content) > settings.rag_max_upload_mb * 1024 * 1024:
        raise DocumentIngestionError(f"文件超过 {settings.rag_max_upload_mb} MB 限制。")
    _validate_magic(suffix, content)
    return safe_name


def save_upload(file_name: str, content: bytes, settings: Settings) -> Path:
    safe_name = validate_upload(file_name, content, settings)
    checksum = sha256(content).hexdigest()
    destination_dir = settings.rag_upload_dir.resolve() / checksum[:2] / checksum
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / safe_name
    if not destination.exists():
        temporary = destination.with_suffix(destination.suffix + ".tmp")
        temporary.write_bytes(content)
        temporary.replace(destination)
    return destination


def ingest_file(file_path: Path, settings: Settings) -> SourceDocument:
    content = file_path.read_bytes()
    safe_name = validate_upload(file_path.name, content, settings)
    checksum = sha256(content).hexdigest()
    suffix = Path(safe_name).suffix.lower()

    if suffix in {".md", ".txt"}:
        text = _decode_text(content)
        page_count = None
        ocr_used = False
    elif suffix == ".docx":
        text = _parse_docx(content)
        page_count = None
        ocr_used = False
    elif suffix == ".pdf":
        text, page_count, ocr_used = _parse_pdf(content, settings)
    else:
        text = _parse_image(content, settings)
        page_count = 1
        ocr_used = True

    cleaned = _clean_text(text)
    if not cleaned:
        raise DocumentIngestionError("未能从文件中提取可检索文本。扫描件请确认 OCR 已启用且图片清晰。")

    title = _extract_title(cleaned, fallback=Path(safe_name).stem)
    return SourceDocument(
        document_id=stable_id(checksum, safe_name),
        file_name=safe_name,
        file_type=suffix.removeprefix("."),
        content=cleaned,
        title=title,
        source_path=str(file_path),
        checksum=checksum,
        page_count=page_count,
        ocr_used=ocr_used,
    )


def _validate_magic(suffix: str, content: bytes) -> None:
    if suffix == ".pdf" and not content.startswith(b"%PDF"):
        raise DocumentIngestionError("文件扩展名为 PDF，但文件内容不是有效 PDF。")
    if suffix == ".docx" and not content.startswith(b"PK"):
        raise DocumentIngestionError("文件扩展名为 DOCX，但文件内容不是有效 Office 文档。")
    if suffix in IMAGE_EXTENSIONS:
        try:
            with Image.open(BytesIO(content)) as image:
                image.verify()
        except Exception as exc:
            raise DocumentIngestionError("图片文件无法验证。") from exc


def _decode_text(content: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="replace")


def _parse_docx(content: bytes) -> str:
    try:
        document = Document(BytesIO(content))
    except Exception as exc:
        raise DocumentIngestionError("DOCX 文件无法解析。") from exc

    sections: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style = getattr(paragraph.style, "name", "") or ""
        if style.startswith("Heading"):
            level_match = re.search(r"(\d+)", style)
            level = min(int(level_match.group(1)) if level_match else 2, 6)
            sections.append(f"{'#' * level} {text}")
        else:
            sections.append(text)

    for table in document.tables:
        rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
        if len(rows) < 2:
            continue
        header = rows[0]
        table_lines = []
        for row in rows[1:]:
            cells = [f"{header[index]}: {value}" for index, value in enumerate(row) if value and index < len(header)]
            if cells:
                table_lines.append("；".join(cells))
        if table_lines:
            sections.append("\n".join(table_lines))
    return "\n\n".join(sections)


def _parse_pdf(content: bytes, settings: Settings) -> tuple[str, int, bool]:
    try:
        document = pdfium.PdfDocument(content)
    except Exception as exc:
        raise DocumentIngestionError("PDF 文件无法解析。") from exc
    page_count = len(document)
    if page_count > settings.rag_max_pdf_pages:
        document.close()
        raise DocumentIngestionError(f"PDF 超过 {settings.rag_max_pdf_pages} 页限制。")

    pages: list[str] = []
    ocr_used = False
    try:
        for page_number in range(page_count):
            page = document[page_number]
            text_page = page.get_textpage()
            try:
                extracted = text_page.get_text_range().strip()
            finally:
                text_page.close()
            if len(re.sub(r"\s+", "", extracted)) < PDF_TEXT_MINIMUM:
                if not settings.rag_enable_ocr:
                    extracted = ""
                else:
                    image = page.render(scale=2).to_pil()
                    buffer = BytesIO()
                    image.save(buffer, format="PNG")
                    extracted = _ocr_image_bytes(buffer.getvalue(), settings)
                    ocr_used = True
            if extracted:
                pages.append(f"[第 {page_number + 1} 页]\n{extracted}")
            page.close()
    finally:
        document.close()
    return "\n\n".join(pages), page_count, ocr_used


def _parse_image(content: bytes, settings: Settings) -> str:
    if not settings.rag_enable_ocr:
        raise DocumentIngestionError("本地 OCR 已关闭，无法解析图片扫描件。")
    return _ocr_image_bytes(content, settings)


def _ocr_image_bytes(content: bytes, settings: Settings) -> str:
    if RapidOCR is None:
        raise DocumentIngestionError("本地 OCR 依赖未安装或未就绪。")
    try:
        with Image.open(BytesIO(content)) as image:
            width, height = image.size
            if width * height > settings.rag_max_image_pixels:
                raise DocumentIngestionError("图片像素超过安全限制。")
        engine = _get_ocr_engine()
        result, _ = engine(content)
    except DocumentIngestionError:
        raise
    except Exception as exc:
        raise DocumentIngestionError("本地 OCR 识别失败，请尝试更清晰的图片或文本型 PDF。") from exc
    if not result:
        return ""
    return "\n".join(line[1] for line in result if len(line) > 1 and line[1])


_ocr_engine = None


def _get_ocr_engine():
    global _ocr_engine
    if _ocr_engine is None:
        _ocr_engine = RapidOCR()
    return _ocr_engine


def _clean_text(text: str) -> str:
    text = text.replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_title(content: str, fallback: str) -> str:
    for line in content.splitlines():
        if line.startswith("# "):
            return line.removeprefix("# ").strip()
    return fallback
