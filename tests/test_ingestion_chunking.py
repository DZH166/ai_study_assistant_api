# -*- coding: utf-8 -*-

from dataclasses import replace
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from docx import Document
from PIL import Image

from app.core.config import get_settings
from app.rag.chunker import chunk_documents
from app.rag.ingestion import ingest_file
from app.rag.models import SourceDocument


def test_ingests_markdown_docx_text_pdf_and_image(tmp_path: Path):
    settings = replace(
        get_settings(),
        rag_upload_dir=tmp_path / "uploads",
        rag_storage_dir=tmp_path / "indexes",
        rag_enable_ocr=True,
    )

    markdown = tmp_path / "知识.md"
    markdown.write_text("# 标题\n\n## 章节\nMarkdown 解析成功。", encoding="utf-8")

    docx_path = tmp_path / "知识.docx"
    document = Document()
    document.add_heading("Word 标题", level=1)
    document.add_paragraph("Word 段落解析成功。")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "字段"
    table.cell(0, 1).text = "结果"
    table.cell(1, 0).text = "DOCX"
    table.cell(1, 1).text = "成功"
    document.save(docx_path)

    pdf_path = tmp_path / "knowledge.pdf"
    _write_text_pdf(pdf_path)

    image_path = tmp_path / "scan.png"
    Image.new("RGB", (800, 300), "white").save(image_path)

    markdown_result = ingest_file(markdown, settings)
    docx_result = ingest_file(docx_path, settings)
    pdf_result = ingest_file(pdf_path, settings)
    with patch("app.rag.ingestion._ocr_image_bytes", return_value="图片 OCR 解析成功"):
        image_result = ingest_file(image_path, settings)

    assert markdown_result.title == "标题"
    assert "Word 段落解析成功" in docx_result.content
    assert "字段: DOCX；结果: 成功" in docx_result.content
    assert pdf_result.page_count == 1
    assert pdf_result.ocr_used is False
    assert "Text PDF parsing succeeded" in pdf_result.content
    assert image_result.ocr_used is True
    assert image_result.content == "图片 OCR 解析成功"


def test_chunker_preserves_heading_page_and_overlap():
    document = SourceDocument(
        document_id="doc",
        file_name="pages.md",
        file_type="md",
        title="总标题",
        source_path="pages.md",
        checksum="checksum",
        page_count=2,
        content=(
            "# 总标题\n"
            "## 第一节\n"
            "[第 1 页]\n"
            "第一句内容较长。第二句内容继续补充。第三句用于触发切块。\n"
            "[第 2 页]\n"
            "第四句位于第二页。"
        ),
    )

    chunks = chunk_documents([document], chunk_size=24, overlap=6)

    assert len(chunks) >= 2
    assert all(chunk.section_title == "总标题 / 第一节" for chunk in chunks)
    assert all(chunk.page_start == 1 and chunk.page_end == 2 for chunk in chunks)
    assert chunks[0].content[-6:] in chunks[1].content


def _write_text_pdf(path: Path) -> None:
    content = b"BT /F1 14 Tf 72 760 Td (Text PDF parsing succeeded.) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(content)).encode("ascii") + b" >>\nstream\n" + content + b"\nendstream",
    ]
    output = BytesIO()
    output.write(b"%PDF-1.4\n")
    offsets = [0]
    for index, value in enumerate(objects, start=1):
        offsets.append(output.tell())
        output.write(f"{index} 0 obj\n".encode("ascii"))
        output.write(value)
        output.write(b"\nendobj\n")
    xref_offset = output.tell()
    output.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.write(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.write(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    path.write_bytes(output.getvalue())
