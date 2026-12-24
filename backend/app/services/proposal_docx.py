"""Editable proposal export based on the available Unhas final-thesis guide.

The faculty's proposal-specific template is not available; its three-chapter
structure and the interpretation of the first-line indent remain provisional.
"""
from __future__ import annotations

import io
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


CHAPTERS = (("bab1", "I", "PENDAHULUAN"), ("bab2", "II", "TINJAUAN PUSTAKA"),
            ("bab3", "III", "METODOLOGI PENELITIAN"))
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
MARKER = re.compile(r"\[S(\d+)\]", re.I)
PLACEHOLDER = re.compile(r"\[(?:Contoh:[^\]]*|Nama Mahasiswa|NIM|Tahun|Judul Proposal Penelitian)\]", re.I)


def normalize_placeholders(text: str) -> str:
    text = re.sub(r"\[PERLU\s+VERIFIKASI(?:\s*:\s*([^\]]+))?\]", lambda m: "[Contoh: " + (m.group(1) or "cocokkan pernyataan dengan sumber") + "]", text, flags=re.I)
    return re.sub(r"\[PERLU\s+DATA(?:\s*:\s*([^\]]+))?\]", lambda m: "[Contoh: " + (m.group(1) or "lengkapi data penelitian") + "]", text, flags=re.I)


def clean(value) -> str:
    return CONTROL.sub("", str(value or ""))


def _font(style, size=10, bold=False):
    style.font.name = "Arial"
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = RGBColor(0, 0, 0)
    style._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Arial")


def _page(section):
    section.page_width, section.page_height = Cm(17.6), Cm(25)
    section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Cm(2.25)
    section.header_distance = Cm(1.1)
    section.different_first_page_header_footer = True


def _page_number(section, start=False):
    section.header.is_linked_to_previous = False
    section.first_page_header.is_linked_to_previous = False
    p = section.header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    p._p.append(field)
    for existing in section._sectPr.findall(qn("w:pgNumType")):
        section._sectPr.remove(existing)
    if start:
        num = OxmlElement("w:pgNumType")
        num.set(qn("w:start"), "1")
        section._sectPr.append(num)


def _author(source):
    authors = clean(source.get("authors")).strip()
    # Crossref stores this field as a comma-separated list of full names.
    names = [a.strip() for a in authors.split(",") if a.strip()]
    if not names:
        return "[Contoh: nama penulis]"
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return " dan ".join(names)
    return names[0] + " dkk."


def _citation(source):
    return f"({_author(source)}, {clean(source.get('_year_label') or source.get('year')) or '[Contoh: tahun]'})"


def _inline(paragraph, text, sources):
    text = normalize_placeholders(clean(text))
    pattern = re.compile(r"\[S\d+\]|\[(?:Contoh:[^\]]*|Nama Mahasiswa|NIM|Tahun|Judul Proposal Penelitian)\]", re.I)
    position = 0
    for match in pattern.finditer(text):
        paragraph.add_run(text[position:match.start()])
        token = match.group()
        marker = MARKER.fullmatch(token)
        if marker and int(marker.group(1)) in sources:
            token = _citation(sources[int(marker.group(1))])
        run = paragraph.add_run(token)
        if not marker or (marker and int(marker.group(1)) not in sources) or "[Contoh:" in token:
            run.font.highlight_color = WD_COLOR_INDEX.YELLOW
        position = match.end()
    paragraph.add_run(text[position:])


def _center(doc, text, size=10, bold=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1
    run = p.add_run(text)
    run.bold, run.font.size = bold, Pt(size)
    return p


def _body(doc, text, sources):
    first = True
    for raw in clean(text).splitlines():
        line = raw.strip()
        if not line:
            continue
        line = re.sub(r"^#{1,6}\s*", "", line)
        line = re.sub(r"\*\*(.*?)\*\*", r"\1", line)
        if re.fullmatch(r"BAB\s+[IVX]+(?:\s*[-—:.]?\s*.*)?", line, re.I):
            continue
        if first and line.upper() in {"PENDAHULUAN", "TINJAUAN PUSTAKA", "METODOLOGI", "METODOLOGI PENELITIAN"}:
            continue
        if re.match(r"^\d+\.\d+(?:\.\d+)*\s+\S", line):
            p = doc.add_paragraph(style="Heading 2")
            p.paragraph_format.keep_with_next = True
            _inline(p, line, sources)
            first = True
        else:
            p = doc.add_paragraph()
            if not first:
                p.paragraph_format.first_line_indent = Cm(1.25)
            _inline(p, line, sources)
            first = False


def build_proposal_docx(project, row) -> bytes:
    doc = Document()
    normal = doc.styles["Normal"]
    _font(normal)
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_before = normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    heading = doc.styles["Heading 2"]
    _font(heading, 10, True)
    heading.paragraph_format.line_spacing = 1
    heading.paragraph_format.space_before = heading.paragraph_format.space_after = Pt(10)
    _page(doc.sections[0])
    doc.core_properties.title = clean(project.title)
    doc.core_properties.subject = "Draf proposal penelitian"

    p = _center(doc, "PROPOSAL PENELITIAN", 11, True)
    p.paragraph_format.space_before = Pt(28)
    title = clean(project.title).strip()
    if not title or title.lower() == "riset baru":
        title = "[Judul Proposal Penelitian]"
    p = _center(doc, "", 11, True)
    p.paragraph_format.space_before = Pt(42)
    _inline(p, title.upper() if not title.startswith("[") else title, {})
    for run in p.runs:
        run.bold = True
        run.font.size = Pt(11)
    p = _center(doc, "", 10)
    p.paragraph_format.space_before = Pt(100)
    _inline(p, "[Nama Mahasiswa]", {})
    p = _center(doc, "", 10)
    _inline(p, "[NIM]", {})
    p = _center(doc, "PROGRAM STUDI SARJANA FISIKA\nUNIVERSITAS HASANUDDIN\nMAKASSAR", 10, True)
    p.paragraph_format.space_before = Pt(100)
    p = _center(doc, "", 10, True)
    _inline(p, "[Tahun]", {})

    sources = {s.get("number"): dict(s) for s in row.sources if isinstance(s.get("number"), int)}
    combined = "\n".join(row.sections.get(k, "") for k, _, _ in CHAPTERS)
    cited = {int(m) for m in MARKER.findall(combined)}
    groups = {}
    for number in sorted(cited):
        source = sources.get(number)
        if source:
            groups.setdefault((_author(source).casefold(), str(source.get("year") or "")), []).append(source)
    for group in groups.values():
        if len(group) > 1:
            for index, source in enumerate(sorted(group, key=lambda item: (clean(item.get("title")).casefold(), clean(item.get("doi"))))):
                # Alphabetic suffixes remain distinct even with more than 26 references.
                n = index
                suffix = ""
                while True:
                    suffix = chr(ord("a") + n % 26) + suffix
                    n = n // 26 - 1
                    if n < 0:
                        break
                source["_year_label"] = (clean(source.get("year")) or "[Contoh: tahun]") + suffix
    for index, (key, roman, title) in enumerate(CHAPTERS):
        section = doc.add_section(WD_SECTION.NEW_PAGE)
        _page(section)
        _page_number(section, start=index == 0)
        p = _center(doc, f"BAB {roman}", 11, True)
        p.paragraph_format.space_after = Pt(11)
        p.paragraph_format.keep_with_next = True
        p = _center(doc, title, 11, True)
        p.paragraph_format.space_after = Pt(20)
        p.paragraph_format.keep_with_next = True
        _body(doc, row.sections.get(key, ""), sources)

    doc.add_page_break()
    p = _center(doc, "DAFTAR PUSTAKA", 11, True)
    p.paragraph_format.space_after = Pt(20)
    p.paragraph_format.keep_with_next = True
    refs = sorted((sources[n] for n in cited if n in sources), key=lambda s: (clean(s.get("authors")).casefold(), str(s.get("year") or ""), clean(s.get("title")).casefold()))
    for source in refs:
        author = clean(source.get("authors")) or "[Contoh: nama penulis]"
        year = clean(source.get("_year_label") or source.get("year")) or "[Contoh: tahun]"
        title = clean(source.get("title")) or "[Contoh: judul sumber]"
        venue = clean(source.get("venue"))
        doi = clean(source.get("doi"))
        text = f"{author} ({year}). {title}."
        if venue:
            text += f" {venue}."
        if doi:
            text += f" https://doi.org/{doi}"
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1
        p.paragraph_format.left_indent = Cm(1.25)
        p.paragraph_format.first_line_indent = Cm(-1.25)
        p.paragraph_format.space_after = Pt(6)
        _inline(p, text, sources)
    output = io.BytesIO()
    doc.save(output)
    return output.getvalue()
