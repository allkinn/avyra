from __future__ import annotations

import io
import json
import re
from typing import Any

import pandas as pd


# XML 1.0 / Excel cells reject these C0 control characters. Tabs, newlines, and
# carriage returns are intentionally preserved because Excel supports them.
_ILLEGAL_XLSX_CHARS = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F]")


def _clean_excel_value(value: Any) -> Any:
    """Remove characters that openpyxl cannot write to an XLSX cell."""
    if isinstance(value, str):
        return _ILLEGAL_XLSX_CHARS.sub(" ", value)
    return value


def papers_dataframe(papers: list[dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for p in papers:
        relevance = json.loads(p.get("relevance_json") or "{}")
        rows.append({
            "Title": p.get("title"), "Year": p.get("year"), "Publication date": p.get("publication_date"),
            "Boundary date uncertain": bool(p.get("date_filter_uncertain")), "Authors": p.get("authors"),
            "Venue": p.get("venue"), "DOI": p.get("doi"), "URL": p.get("url"),
            "Publication type": p.get("publication_type"), "Sources": ", ".join(json.loads(p.get("sources_json") or "[]")),
            "Citation count": p.get("citation_count"), "Retracted flag": bool(p.get("is_retracted")),
            "Open access PDF": p.get("open_access_pdf"), "Relevance score": p.get("relevance_score"),
            "Relevance components": json.dumps(relevance.get("relevance_components", {}), ensure_ascii=False),
            "Abstract": p.get("abstract"),
        })
    return pd.DataFrame(rows)


def export_xlsx(papers: list[dict[str, Any]]) -> bytes:
    data = papers_dataframe(papers)
    # Sanitize every text cell at the export boundary. Keep the original values
    # in SQLite and in other exports; only XLSX-incompatible controls are replaced.
    data = data.apply(lambda column: column.map(_clean_excel_value))
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        data.to_excel(writer, index=False, sheet_name="Ranked Papers")
        for sheet in writer.book.worksheets:
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            for column_cells in sheet.columns:
                max_length = min(55, max(12, max(len(str(c.value or "")) for c in column_cells[:100]) + 2))
                sheet.column_dimensions[column_cells[0].column_letter].width = max_length
    return output.getvalue()


def export_csv(papers: list[dict[str, Any]]) -> bytes:
    return papers_dataframe(papers).to_csv(index=False).encode("utf-8-sig")


def export_bibtex(papers: list[dict[str, Any]]) -> bytes:
    entries = []
    for i, p in enumerate(papers, start=1):
        doi = p.get("doi") or ""
        keybase = (doi.split("/")[-1] if doi else (p.get("title") or f"paper{i}").split(" ")[0])
        key = re.sub(r"[^A-Za-z0-9]+", "", keybase)[:24] or f"paper{i}"
        fields = {
            "title": p.get("title") or "",
            "author": p.get("authors") or "",
            "year": p.get("year") or "",
            "journal": p.get("venue") or "",
            "doi": doi,
            "url": p.get("url") or "",
        }
        body = ",\n".join(f"  {k} = {{{str(v).replace('{', '').replace('}', '')}}}" for k, v in fields.items() if v)
        entries.append(f"@article{{{key},\n{body}\n}}")
    return ("\n\n".join(entries)).encode("utf-8")
