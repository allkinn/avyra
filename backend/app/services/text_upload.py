import io
import json
import re
from collections import Counter
import zipfile

import pymupdf
from fastapi import HTTPException, Request

from litreview.document import clean_text, extract_document_text


# Bound decompressed input separately from the per-request model context.
MAX_UPLOAD = 5 * 1024 * 1024
MAX_TEXT = 8 * 1024 * 1024
MODEL_INPUT = 40_000


def _cost(text: str) -> int:
    return len(json.dumps(text, ensure_ascii=False)) - 2


def document_context(text: str, query: str, budget: int) -> str:
    """Select passages within a JSON character budget without editing stored text."""
    if len(text) <= budget and _cost(text) <= budget:
        return text
    if budget < 128:
        return ""
    # A small overlap keeps terms that straddle two blocks searchable.
    stride = min(1200, max(64, budget // 4))
    offsets = range(0, len(text), stride)
    terms = set(re.findall(r"[\w-]{2,}", query.casefold()))
    terms -= {"dan", "yang", "untuk", "dari", "ini", "itu", "apa", "atau", "dengan", "pada", "di"}
    matches = []
    frequency = Counter()
    for start in offsets:
        block = text[start:start + stride + 48]
        found = terms.intersection(re.findall(r"[\w-]{2,}", block.casefold())) if terms else set()
        matches.append(found)
        frequency.update(found)
    # Prefer specific terms over terms that occur on nearly every page.
    scores = [sum(1 / frequency[word] for word in found) for found in matches]
    ranked = sorted((i for i, score in enumerate(scores) if score), key=scores.__getitem__, reverse=True)
    last = len(offsets) - 1
    # Cover the full span even for a general question with no matching terms.
    spread = [last * i // 8 for i in (4, 2, 6, 1, 3, 5, 7)]
    order = dict.fromkeys([*ranked[:1], 0, last, *ranked, *spread, *range(last)])
    selected = {}
    for i in order:
        start = offsets[i]
        header = f"\n[Cuplikan {i+1}/{last+1}]\n"
        passage = text[start:start + stride + 48]
        available = budget - _cost(header)
        if available < 64:
            break
        length = _cost(passage)
        if length > available:
            passage = passage[:available]
            while _cost(passage) > available:
                passage = passage[:len(passage) * 9 // 10]
        selected[i] = header + passage
        budget -= _cost(selected[i])
    return "".join(selected[i] for i in sorted(selected))


async def read_text_upload(request: Request, filename: str):
    name = filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1][:180]
    if not name.lower().endswith((".pdf", ".docx", ".txt")):
        raise HTTPException(status_code=422, detail="Gunakan PDF teks, DOCX, atau TXT.")
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_UPLOAD:
            raise HTTPException(status_code=413, detail="Dokumen maksimal 5 MB.")
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data:
        raise HTTPException(status_code=422, detail="Dokumen kosong.")
    try:
        if name.lower().endswith(".docx"):
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if sum(item.file_size for item in archive.infolist()) > 30 * 1024 * 1024:
                    raise ValueError("Dokumen terlalu besar.")
        if name.lower().endswith(".pdf"):
            with pymupdf.open(stream=data, filetype="pdf") as document:
                pages, total = [], 0
                for page in document:
                    page_text = page.get_text("text")
                    total += len(page_text) + 1
                    if total > MAX_TEXT:
                        raise HTTPException(413, "Hasil ekstraksi terlalu besar. Pisahkan dokumen menjadi beberapa file.")
                    pages.append(page_text)
                text = clean_text("\n".join(pages))
        else:
            text = extract_document_text(name, data)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Dokumen tidak dapat dibaca. Gunakan file valid dengan teks yang dapat disalin.") from exc
    if len(text.strip()) < 3:
        raise HTTPException(status_code=422, detail="Tidak ada teks yang dapat dibaca. PDF hasil pindai perlu OCR terlebih dahulu.")
    if len(text) > MAX_TEXT:
        raise HTTPException(413, "Hasil ekstraksi terlalu besar. Pisahkan dokumen menjadi beberapa file.")
    return {"filename": name, "text": text}
