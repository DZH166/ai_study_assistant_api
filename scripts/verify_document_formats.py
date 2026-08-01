# -*- coding: utf-8 -*-

"""生成并验证 Markdown、DOCX、文本 PDF、图片扫描件和扫描 PDF。"""

from __future__ import annotations

from dataclasses import replace
from io import BytesIO
import os
from pathlib import Path
import shutil
import sys

from docx import Document
from PIL import Image, ImageDraw, ImageFont


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings
from app.rag.ingestion import ingest_file


TEMP_DIR = PROJECT_ROOT / "storage" / "verification_documents"


def get_chinese_font(size: int):
    configured = os.getenv("RAG_TEST_FONT")
    candidates = [
        Path(configured).expanduser() if configured else None,
        Path(r"C:\Windows\Fonts\msyh.ttc"),
        Path(r"C:\Windows\Fonts\simhei.ttf"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/System/Library/Fonts/PingFang.ttc"),
    ]
    for path in candidates:
        if path and path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def _write_text_pdf(path: Path) -> None:
    content = (
        b"BT /F1 14 Tf 72 760 Td (Text PDF parsing succeeded.) Tj "
        b"0 -28 Td /F1 12 Tf (FastAPI document upload test.) Tj ET"
    )
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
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


def create_fixtures() -> list[Path]:
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    paths = []

    markdown = TEMP_DIR / "验证资料.md"
    markdown.write_text("# Markdown 验证\n\n## 核心概念\nMarkdown 上传解析成功。", encoding="utf-8")
    paths.append(markdown)

    docx_path = TEMP_DIR / "验证资料.docx"
    document = Document()
    document.add_heading("Word 验证", level=1)
    document.add_heading("表格说明", level=2)
    document.add_paragraph("Word 文档段落解析成功。")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "项目"
    table.cell(0, 1).text = "结果"
    table.cell(1, 0).text = "DOCX"
    table.cell(1, 1).text = "解析成功"
    document.save(docx_path)
    paths.append(docx_path)

    pdf_path = TEMP_DIR / "验证资料.pdf"
    _write_text_pdf(pdf_path)
    paths.append(pdf_path)

    image = Image.new("RGB", (1000, 360), "white")
    draw = ImageDraw.Draw(image)
    font = get_chinese_font(42)
    draw.text((50, 70), "扫描图片 OCR 验证成功", fill="black", font=font)
    draw.text((50, 150), "知识库可以识别图片中的中文文字", fill="black", font=font)
    image_path = TEMP_DIR / "验证扫描图片.png"
    image.save(image_path)
    paths.append(image_path)

    scanned_pdf_path = TEMP_DIR / "验证扫描资料.pdf"
    image.save(scanned_pdf_path, format="PDF", resolution=150)
    paths.append(scanned_pdf_path)
    return paths


def main() -> None:
    settings = replace(
        get_settings(),
        rag_upload_dir=TEMP_DIR,
        rag_storage_dir=PROJECT_ROOT / "storage" / "verification_index",
        rag_enable_ocr=True,
    )
    results = []
    try:
        for path in create_fixtures():
            document = ingest_file(path, settings)
            results.append(
                {
                    "file": path.name,
                    "type": document.file_type,
                    "page_count": document.page_count,
                    "ocr_used": document.ocr_used,
                    "preview": document.content[:120].replace("\n", " "),
                }
            )
            assert document.content.strip(), path.name
        assert any(item["type"] == "docx" and "解析成功" in item["preview"] for item in results)
        assert any(item["file"] == "验证扫描图片.png" and item["ocr_used"] for item in results)
        assert any(item["file"] == "验证扫描资料.pdf" and item["ocr_used"] for item in results)
        for item in results:
            print(item)
        print("DOCUMENT_FORMATS_OK")
    finally:
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
        shutil.rmtree(PROJECT_ROOT / "storage" / "verification_index", ignore_errors=True)


if __name__ == "__main__":
    main()
