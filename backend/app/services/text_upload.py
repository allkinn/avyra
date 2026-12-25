import io
import zipfile

import fitz
from fastapi import HTTPException, Request

from litreview.document import clean_text, extract_document_text


async def read_text_upload(request: Request, filename: str):
    name = filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1][:180]
    if not name.lower().endswith((".pdf", ".docx", ".txt")):
        raise HTTPException(status_code=422, detail="Gunakan PDF teks, DOCX, atau TXT.")
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > 5 * 1024 * 1024:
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
            with fitz.open(stream=data, filetype="pdf") as document:
                if len(document) > 100:
                    raise ValueError("Maksimal 100 halaman.")
                text = clean_text("\n".join(page.get_text("text") for page in document))
        else:
            text = extract_document_text(name, data)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Dokumen tidak dapat dibaca. Gunakan file valid dengan teks yang dapat disalin.") from exc
    if len(text.strip()) < 3:
        raise HTTPException(status_code=422, detail="Tidak ada teks yang dapat dibaca. PDF hasil pindai perlu OCR terlebih dahulu.")
    if len(text) > 8000:
        raise HTTPException(status_code=422, detail="Teks lebih dari 8.000 karakter. Ringkas dokumen dan unggah kembali.")
    return {"filename": name, "text": text}
