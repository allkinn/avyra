import io
from types import SimpleNamespace

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from backend.app.services.proposal_docx import build_proposal_docx, normalize_placeholders


def test_format_citations_and_placeholders_without_mutating_draft():
    project = SimpleNamespace(title='Riset Baru')
    source = {'number': 2, 'doi': '10.1234/example', 'authors': 'Ani, Budi', 'year': 2024,
              'title': 'Contoh sumber', 'venue': 'Jurnal'}
    draft = {'bab1': '1.1 Latar Belakang\nRujukan [S2]. [PERLU DATA]',
             'bab2': 'Teori [S2]', 'bab3': 'Metode [S9]'}
    row = SimpleNamespace(sections=draft.copy(), sources=[source, {'number': 3, 'doi': '10.1/unused', 'title': 'Tidak dikutip'}])
    doc = Document(io.BytesIO(build_proposal_docx(project, row)))
    text = '\n'.join(p.text for p in doc.paragraphs)
    assert '(Ani dan Budi, 2024)' in text
    assert '[S9]' in text and '10.1/unused' not in text
    assert '[PERLU DATA]' not in text and '[Contoh: lengkapi data penelitian]' in text
    assert row.sections == draft
    assert '[Judul Proposal Penelitian]' in text
    assert len(doc.sections) == 4
    assert all(abs(s.page_width - Cm(17.6)) < 1000 and abs(s.top_margin - Cm(2.25)) < 1000 for s in doc.sections)
    assert doc.styles['Normal'].font.name == 'Arial' and doc.styles['Normal'].font.size == Pt(10)
    assert doc.styles['Normal'].paragraph_format.alignment == WD_ALIGN_PARAGRAPH.JUSTIFY
    assert all(s.different_first_page_header_footer for s in doc.sections)
    assert doc.sections[1]._sectPr.find(qn('w:pgNumType')).get(qn('w:start')) == '1'
    assert all(s._sectPr.find(qn('w:pgNumType')) is None for s in doc.sections[2:])
    highlighted = [r.text for p in doc.paragraphs for r in p.runs if r.font.highlight_color == WD_COLOR_INDEX.YELLOW]
    assert '[S9]' in highlighted and '[Contoh: lengkapi data penelitian]' in highlighted


def test_normalize_old_flags():
    assert normalize_placeholders('[PERLU VERIFIKASI] [PERLU DATA: lokasi]') == '[Contoh: cocokkan pernyataan dengan sumber] [Contoh: lokasi]'
