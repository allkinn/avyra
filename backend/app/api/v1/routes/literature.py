from __future__ import annotations

import io
import os
import re
import zipfile
from collections import Counter
from datetime import date
from urllib.parse import quote, urlparse

import fitz
import requests
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.api.v1.routes.discussion import confirmed_plan
from backend.app.api.v1.routes.supervisor import require_project
from backend.app.core.database import get_db
from backend.app.models.project import utc_now
from backend.app.models.proposal import ProposalWorkspace
from litreview.document import extract_document_text
from litreview.sources import deduplicate_papers, normalize_doi, search_all

router = APIRouter(prefix="/projects/{project_id}/literature", tags=["literature research"])
MAX_UPLOAD = 5 * 1024 * 1024
MAX_ARTICLE_PDF = 20 * 1024 * 1024
STOPWORDS = set("the and for with from that this study research using based system systems using analysis results data a an of in on to is are was as by or we its their paper article method metode penelitian untuk yang dengan dan dari pada adalah suatu serta terhadap dalam secara ini itu telah dapat dilakukan oleh berdasarkan jurnal hasil sebagai pengaruh menggunakan terhadap sistem perancangan pengembangan".split())
DOI = re.compile(r"10\.\d{4,9}/[^\s<>\"']+")


class SearchInput(BaseModel):
    query: str = Field(min_length=3, max_length=300)
    version: int = Field(ge=0)
    use_sciencedirect: bool = False
    auto_select: bool = False
    open_only: bool = False
    elsevier_only: bool = False
    year_from: int | None = Field(default=None, ge=1900, le=2100)
    year_to: int | None = Field(default=None, ge=1900, le=2100)


class SelectionInput(BaseModel):
    dois: list[str] = Field(max_length=100)
    version: int = Field(ge=0)


class MatrixInput(BaseModel):
    doi: str = Field(min_length=5, max_length=300)
    version: int = Field(ge=0)
    problem: str = Field(default="", max_length=3000)
    method: str = Field(default="", max_length=3000)
    data: str = Field(default="", max_length=3000)
    findings: str = Field(default="", max_length=3000)
    limitations: str = Field(default="", max_length=3000)
    gap: str = Field(default="", max_length=3000)
    evidence: str = Field(default="", max_length=3000)


class RemoveInput(BaseModel):
    doi: str = Field(min_length=5, max_length=300)
    version: int = Field(ge=0)


def terms(text: str) -> list[str]:
    return [word for word in re.findall(r"[^\W\d_][\w-]{2,}", text.casefold(), re.UNICODE) if word not in STOPWORDS and len(word) <= 40]


def rank(source: dict, query: str) -> tuple[int, list[str]]:
    wanted = list(dict.fromkeys(terms(query)))[:30]
    title = set(terms(str(source.get("title") or "")))
    abstract = set(terms(str(source.get("abstract") or "")))
    matched = [word for word in wanted if word in title or word in abstract]
    return sum(3 * (word in title) + (word in abstract) for word in wanted), matched


def workspace(db: Session, project_id: str) -> ProposalWorkspace:
    project = require_project(db, project_id)
    if project.current_stage == "discovery":
        raise HTTPException(status_code=409, detail="Selesaikan Discovery sebelum membuka riset literatur.")
    row = db.get(ProposalWorkspace, project_id)
    if row is None:
        row = ProposalWorkspace(project_id=project_id, sources=[], selected_dois=[], sections={}, review="", version=0)
        db.add(row)
        try:
            db.commit()
            db.refresh(row)
        except IntegrityError:
            db.rollback()
            row = db.get(ProposalWorkspace, project_id)
            if row is None:
                raise
    return row


def snapshot(row: ProposalWorkspace, query: str = "", warnings: list[str] | None = None) -> dict:
    sources = []
    for source in row.sources:
        score, matches = rank(source, query)
        sources.append({**source, "relevance_score": score, "matched_terms": matches})
    if query:
        sources.sort(key=lambda source: (-source["relevance_score"], source["number"]))
    return {"version": row.version, "sources": sources,
            "has_draft": any(row.sections.get(k, "").strip() for k in ("bab1", "bab2", "bab3")),
            "priority": row.sections.get("_priority", []), "selected_dois": row.selected_dois,
            "warnings": warnings or [], "sciencedirect_configured": bool(os.getenv("ELSEVIER_API_KEY", "").strip())}


def save(db: Session, row: ProposalWorkspace, version: int, **values) -> ProposalWorkspace:
    values.update(version=version + 1, updated_at=utc_now())
    result = db.execute(update(ProposalWorkspace).where(
        ProposalWorkspace.project_id == row.project_id, ProposalWorkspace.version == version
    ).values(**values))
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Pilihan literatur telah berubah di tab lain. Muat ulang sebelum melanjutkan.")
    db.commit()
    db.expire_all()
    return db.get(ProposalWorkspace, row.project_id)


def search_sciencedirect(query: str, year_from: int | None = None, year_to: int | None = None) -> list[dict]:
    key = os.getenv("ELSEVIER_API_KEY", "").strip()
    if not key:
        raise ValueError("ScienceDirect belum dikonfigurasi: ELSEVIER_API_KEY tidak tersedia di backend.")
    headers = {"X-ELS-APIKey": key, "Accept": "application/json"}
    token = os.getenv("ELSEVIER_INST_TOKEN", "").strip()
    if token:
        headers["X-ELS-Insttoken"] = token
    if len(query) > 250:
        raise ValueError("Kata kunci ScienceDirect maksimal 250 karakter.")
    params = {"qs": query, "display": {"offset": 0, "show": 25, "sortBy": "relevance"}}
    if year_from is not None or year_to is not None:
        params["date"] = f"{year_from or 1900}-{year_to or date.today().year}"
    response = requests.put("https://api.elsevier.com/content/search/sciencedirect", json=params, headers=headers, timeout=25, allow_redirects=False)
    response.raise_for_status()
    result = response.json()
    if not isinstance(result, dict) or (not isinstance(result.get("results"), list) and not (result.get("results") is None and result.get("resultsFound") == 0)):
        raise ValueError("Format hasil ScienceDirect tidak dikenali.")
    output = []
    for entry in result.get("results") or []:
        if not isinstance(entry, dict):
            continue
        doi = normalize_doi(entry.get("doi") or "")
        if not doi:
            continue
        date_text = str(entry.get("publicationDate") or "")
        authors = entry.get("authors") if isinstance(entry.get("authors"), list) else []
        names = [str(author.get("name") or "").strip() for author in authors if isinstance(author, dict)]
        oa = entry.get("openAccess")
        output.append({"doi": doi, "title": entry.get("title") or "", "authors": ", ".join(name for name in names if name),
            "year": int(date_text[:4]) if date_text[:4].isdigit() else None, "venue": entry.get("sourceTitle") or "",
            "abstract": "", "source": "ScienceDirect", "is_open_access": oa if isinstance(oa, bool) else None})
    return output


@router.get("")
def get_literature(project_id: str, query: str = "", db: Session = Depends(get_db)) -> dict:
    row = workspace(db, project_id)
    plan = confirmed_plan(db, require_project(db, project_id))
    return {**snapshot(row, query[:300] or (plan or {}).get("keywords", "")), "direction": plan}


@router.post("/search")
def search(project_id: str, payload: SearchInput, db: Session = Depends(get_db)) -> dict:
    row = workspace(db, project_id)
    query = payload.query.strip()
    if len(query) < 3 or not terms(query):
        raise HTTPException(status_code=422, detail="Masukkan kata kunci penelitian yang jelas.")
    if payload.version != row.version:
        raise HTTPException(status_code=409, detail="Pilihan literatur telah berubah di tab lain. Muat ulang sebelum melanjutkan.")
    start_year = payload.year_from or 1900
    end_year = payload.year_to or date.today().year
    if start_year > end_year:
        raise HTTPException(status_code=422, detail="Tahun awal tidak boleh lebih besar dari tahun akhir.")
    start_date = date(start_year, 1, 1)
    end_date = date(end_year, 12, 31) if payload.year_to else date.today()
    try:
        papers, warnings = search_all(query, start_date, end_date, 25, ["Crossref", "OpenAlex"])
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Pencarian literatur gagal. Sumber sebelumnya tetap tersimpan.") from exc
    base_failed = len(warnings) >= 2
    science_succeeded = False
    if payload.use_sciencedirect:
        try:
            papers.extend(search_sciencedirect(query, payload.year_from, payload.year_to))
            science_succeeded = True
        except ValueError:
            warnings.append("ScienceDirect: periksa format respons dan pastikan kata kunci tidak lebih dari 250 karakter.")
        except (requests.RequestException, TypeError, KeyError) as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            warnings.append(f"ScienceDirect: {'HTTP ' + str(status) if status else 'belum tersedia; periksa konfigurasi dan hak akses institusi'}.")
    if not papers and base_failed and not science_succeeded:
        raise HTTPException(status_code=502, detail="Pencarian gagal di sumber metadata. Periksa koneksi atau kuota; sumber lama tetap tersimpan.")
    retained = [dict(x) for x in row.sources]
    by_doi = {item.get("doi"): item for item in retained}
    next_marker = max((item.get("number", 0) for item in retained), default=0) + 1
    found = set()
    for paper in deduplicate_papers(papers):
        doi = normalize_doi(str(paper.get("doi") or ""))
        if not DOI.fullmatch(doi) or paper.get("is_retracted"):
            continue
        found.add(doi)
        if doi in by_doi:
            existing = by_doi[doi]
            for key in ("abstract", "authors", "venue", "publisher", "year", "is_open_access", "oa_status", "open_access_pdf"):
                if existing.get(key) in (None, "") and paper.get(key) not in (None, ""):
                    existing[key] = paper[key]
            found_sources = existing.get("sources") or ([existing.get("source")] if existing.get("source") else [])
            additions = paper.get("sources") or ([paper.get("source")] if paper.get("source") else [])
            existing["sources"] = list(dict.fromkeys(item for item in found_sources + additions if item))
            continue
        if len(retained) >= 100:
            if len(warnings) == 0 or not warnings[-1].startswith("Batas 100"):
                warnings.append("Batas 100 sumber per riset tercapai. Hapus sumber lama untuk menambah artikel.")
            continue
        link = str(paper.get("open_access_pdf") or "")
        if urlparse(link).scheme != "https":
            link = ""
        record = {"doi": doi, "number": next_marker, "title": str(paper.get("title") or "")[:1000],
            "authors": str(paper.get("authors") or "")[:1500], "year": paper.get("year"),
            "venue": str(paper.get("venue") or "")[:500], "publisher": str(paper.get("publisher") or "")[:500], "abstract": str(paper.get("abstract") or "")[:2500],
            "source": str(paper.get("source") or "")[:100], "sources": paper.get("sources") or [paper.get("source") or ""], "is_open_access": paper.get("is_open_access"),
            "oa_status": str(paper.get("oa_status") or "")[:80], "open_access_pdf": link}
        retained.append(record)
        by_doi[doi] = record
        next_marker += 1
    changes = {}
    if payload.auto_select:
        # Only hits from this search are eligible. Keep previous explicit choices and opt-outs.
        excluded = set(row.sections.get("_excluded", []))
        eligible = []
        for item in retained:
            if item["doi"] not in found or item["doi"] in excluded:
                continue
            year = item.get("year")
            if (payload.year_from or payload.year_to) and not (year and start_year <= year <= end_year):
                continue
            if payload.open_only and item.get("is_open_access") is not True:
                continue
            if payload.elsevier_only and "elsevier" not in (item.get("publisher") or "").lower():
                continue
            score, _ = rank(item, query)
            if score > 0:
                eligible.append((-score, -int(year or 0), item["doi"]))
        previous = row.sections.get("_priority", [])
        manual = [d for d in row.selected_dois if d not in previous]
        ordered = [d for _, _, d in sorted(eligible) if d not in manual]
        priority = ordered[:10]
        if eligible:
            chosen = manual + priority
            changes["sections"] = {**row.sections, "_priority": priority}
            if chosen != row.selected_dois:
                changes.update(selected_dois=chosen, review="")
                changes["sections"]["_revision_preview"] = None
        if len(eligible) < 10:
            warnings.append(f"Hanya {len(eligible)} sumber relevan dari pencarian ini yang lolos filter dan belum dikecualikan. Coba perluas rentang atau kata kunci.")
        if not eligible and row.selected_dois:
            warnings.append("Pilihan sebelumnya tetap tersimpan. Periksa lagi sebelum menyusun draf.")
    row = save(db, row, payload.version, sources=retained, **changes)
    return snapshot(row, query, warnings)


def selection_notes(row, chosen):
    excluded = (set(row.sections.get("_excluded", [])) | set(row.selected_dois)) - set(chosen)
    return {**row.sections, "_revision_preview": None, "_excluded": sorted(excluded),
            "_priority": [d for d in row.sections.get("_priority", []) if d in chosen]}


@router.put("/sources")
def select_sources(project_id: str, payload: SelectionInput, query: str = "", db: Session = Depends(get_db)) -> dict:
    row = workspace(db, project_id)
    available = {source["doi"] for source in row.sources}
    if len(set(payload.dois)) != len(payload.dois) or not set(payload.dois).issubset(available):
        raise HTTPException(status_code=422, detail="Pilih sumber dari hasil pencarian yang tersedia.")
    return snapshot(save(db, row, payload.version, selected_dois=payload.dois, review="",
                         sections=selection_notes(row, payload.dois)), query[:300])


@router.put("/matrix")
def update_matrix(project_id: str, payload: MatrixInput, query: str = "", db: Session = Depends(get_db)) -> dict:
    row = workspace(db, project_id)
    sources = [dict(source) for source in row.sources]
    source = next((item for item in sources if item.get("doi") == payload.doi), None)
    if source is None:
        raise HTTPException(status_code=404, detail="Sumber tidak ditemukan.")
    source["matrix"] = {key: getattr(payload, key).strip() for key in
                        ("problem", "method", "data", "findings", "limitations", "gap", "evidence")}
    return snapshot(save(db, row, payload.version, sources=sources), query[:300])


@router.post("/remove")
def remove_source(project_id: str, payload: RemoveInput, query: str = "", db: Session = Depends(get_db)) -> dict:
    row = workspace(db, project_id)
    source = next((item for item in row.sources if item.get("doi") == payload.doi), None)
    if source is None:
        raise HTTPException(status_code=404, detail="Sumber tidak ditemukan.")
    combined = "\n".join(str(value) for value in row.sections.values())
    if re.search(r"\[S" + str(source["number"]) + r"\]", combined, flags=re.I):
        raise HTTPException(status_code=409, detail="Sumber masih dikutip di draf proposal. Hapus atau ubah sitasinya dahulu.")
    return snapshot(save(db, row, payload.version,
        sources=[item for item in row.sources if item.get("doi") != payload.doi],
        sections=selection_notes(row, [doi for doi in row.selected_dois if doi != payload.doi]),
        selected_dois=[doi for doi in row.selected_dois if doi != payload.doi], review=""), query[:300])


def ris_value(value: object) -> str:
    return re.sub(r"[\x00-\x1f\x7f]+", " ", str(value or "")).strip()


@router.get("/citations.ris")
def export_citations(project_id: str, doi: str | None = None, db: Session = Depends(get_db)) -> Response:
    row = workspace(db, project_id)
    wanted = {doi} if doi else set(row.selected_dois)
    sources = [source for source in row.sources if source.get("doi") in wanted]
    if not sources:
        raise HTTPException(status_code=404 if doi else 422, detail="Pilih sumber yang tersedia sebelum mengunduh sitasi.")
    records = []
    for source in sources:
        lines = ["TY  - JOUR"]
        if source.get("title"):
            lines.append("TI  - " + ris_value(source["title"]))
        for author in str(source.get("authors") or "").split(","):
            if ris_value(author):
                lines.append("AU  - " + ris_value(author))
        for field, key in (("PY", "year"), ("JO", "venue"), ("DO", "doi")):
            if source.get(key):
                lines.append(field + "  - " + ris_value(source[key]))
        if source.get("doi"):
            lines.append("UR  - https://doi.org/" + quote(str(source["doi"]), safe="/"))
        lines.append("ER  - ")
        records.append("\r\n".join(lines))
    return Response(content=("\r\n\r\n".join(records) + "\r\n").encode("utf-8"),
        media_type="application/x-research-info-systems; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="avyra-referensi.ris"', "Cache-Control": "no-store"})


@router.get("/sciencedirect.pdf")
def download_sciencedirect_pdf(project_id: str, doi: str, db: Session = Depends(get_db)) -> Response:
    row = workspace(db, project_id)
    source = next((item for item in row.sources if item.get("doi") == doi), None)
    if not source or not DOI.fullmatch(doi):
        raise HTTPException(status_code=404, detail="Sumber tidak ditemukan di riset ini.")
    key = os.getenv("ELSEVIER_API_KEY", "").strip()
    if not key:
        raise HTTPException(status_code=409, detail="API ScienceDirect belum dikonfigurasi di backend.")
    headers = {"X-ELS-APIKey": key, "Accept": "application/pdf"}
    token = os.getenv("ELSEVIER_INST_TOKEN", "").strip()
    if token:
        headers["X-ELS-Insttoken"] = token
    response = None
    try:
        response = requests.get("https://api.elsevier.com/content/article/doi/" + quote(doi, safe=""),
            headers=headers, timeout=(5, 35), stream=True, allow_redirects=False)
        if response.status_code in (401, 403):
            raise HTTPException(status_code=403, detail="ScienceDirect menolak akses PDF. Periksa hak akses API, institusi, dan artikel ini.")
        if response.status_code == 404:
            raise HTTPException(status_code=404, detail="PDF tidak ditemukan di ScienceDirect untuk DOI ini.")
        if not 200 <= response.status_code < 300:
            raise HTTPException(status_code=502, detail=f"ScienceDirect belum dapat menyediakan PDF (HTTP {response.status_code}).")
        data = bytearray()
        for chunk in response.iter_content(chunk_size=65536):
            data.extend(chunk)
            if len(data) > MAX_ARTICLE_PDF:
                raise HTTPException(status_code=413, detail="PDF melebihi batas unduhan 20 MB.")
        if not data.startswith(b"%PDF-"):
            raise HTTPException(status_code=502, detail="ScienceDirect tidak mengembalikan PDF yang valid. Coba buka artikel melalui DOI.")
        return Response(content=bytes(data), media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="avyra-source-{int(source["number"])}.pdf"', "Cache-Control": "no-store"})
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail="Tidak dapat menghubungi ScienceDirect. Periksa koneksi dan coba lagi.") from exc
    finally:
        if response is not None:
            response.close()


@router.post("/document")
async def document(project_id: str, request: Request, filename: str = "", db: Session = Depends(get_db)) -> dict:
    workspace(db, project_id)
    name = filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1][:180]
    if not name.lower().endswith((".pdf", ".docx", ".txt")):
        raise HTTPException(status_code=422, detail="Gunakan dokumen PDF, DOCX, atau TXT.")
    chunks = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_UPLOAD:
            raise HTTPException(status_code=413, detail="Dokumen terlalu besar. Maksimal 5 MB.")
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data:
        raise HTTPException(status_code=422, detail="Dokumen kosong.")
    try:
        if name.lower().endswith(".docx"):
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if sum(item.file_size for item in archive.infolist()) > 30 * 1024 * 1024:
                    raise ValueError("Isi DOCX terlalu besar untuk diproses.")
        if name.lower().endswith(".pdf"):
            parts = []
            used = 0
            with fitz.open(stream=data, filetype="pdf") as pdf:
                for page in pdf:
                    part = page.get_text("text")[:150000 - used]
                    parts.append(part)
                    used += len(part)
                    if used >= 150000 or len(parts) >= 100:
                        break
            text = "\n".join(parts)
            if len(text.strip()) < 100:
                raise ValueError("PDF tidak memiliki cukup teks yang dapat dibaca.")
        else:
            text = extract_document_text(name, data)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Dokumen tidak dapat dibaca. Pastikan file valid dan PDF memiliki teks yang bisa disalin.") from exc
    found = Counter(terms(text[:150000]))
    suggested = [word for word, _ in found.most_common(12)]
    if not suggested:
        raise HTTPException(status_code=422, detail="Tidak ada teks yang bisa digunakan sebagai kata kunci.")
    return {"filename": name, "suggested_terms": suggested, "characters_used": min(len(text), 150000),
            "message": "Tinjau dan ubah kata kunci sebelum mencari. Dokumen diproses lokal dan tidak disimpan."}
