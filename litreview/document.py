from __future__ import annotations

import io
import re
from typing import Iterable

import pymupdf
from docx import Document


def extract_document_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        doc = pymupdf.open(stream=data, filetype="pdf")
        pages = [page.get_text("text") for page in doc]
        text = "\n\n".join(pages)
        if len(text.strip()) < 100:
            raise ValueError(
                "Teks PDF terlalu sedikit. Kemungkinan PDF berupa scan/gambar. "
                "Versi MVP belum menjalankan OCR; gunakan PDF yang memiliki text layer."
            )
        return clean_text(text)
    if name.endswith(".docx"):
        doc = Document(io.BytesIO(data))
        chunks = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                chunks.append(" | ".join(cell.text.strip() for cell in row.cells))
        return clean_text("\n".join(chunks))
    if name.endswith(".txt"):
        return clean_text(data.decode("utf-8", errors="replace"))
    raise ValueError("Format belum didukung. Gunakan PDF, DOCX, atau TXT.")


def clean_text(text: str) -> str:
    # Normalize CRLF as a single line break before handling lone CR characters.
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf_pages(data: bytes) -> list[dict[str, object]]:
    doc = pymupdf.open(stream=data, filetype="pdf")
    pages: list[dict[str, object]] = []
    for idx, page in enumerate(doc, start=1):
        page_text = clean_text(page.get_text("text"))
        if page_text:
            pages.append({"page": idx, "text": page_text})
    if not pages:
        raise ValueError("Tidak menemukan text layer pada PDF paper.")
    return pages


def page_text_for_llm(pages: Iterable[dict[str, object]], max_chars: int = 50000) -> str:
    output: list[str] = []
    used = 0
    for item in pages:
        chunk = f"[PAGE {item['page']}]\n{item['text']}\n"
        remaining = max_chars - used
        if remaining <= 0:
            break
        if len(chunk) > remaining:
            chunk = chunk[:remaining]
        output.append(chunk)
        used += len(chunk)
    return "\n".join(output)
