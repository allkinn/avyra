from __future__ import annotations

from litreview.document import clean_text


def test_clean_text_normalizes_line_endings_and_spacing() -> None:
    value = "first\r\nline\x00\t  with spacing\n\n\nnext"
    assert clean_text(value) == "first\nline with spacing\n\nnext"
