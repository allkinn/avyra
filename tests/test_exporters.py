from __future__ import annotations

from io import BytesIO

from openpyxl import load_workbook

from litreview.exporters import export_xlsx


def test_xlsx_export_sanitizes_xml_control_characters() -> None:
    abstract = (
        "Residential PV and battery systems improve self\x02consumption.\n"
        "A second line remains intact.\tTabbed text is supported."
    )
    payload = export_xlsx(
        [{"title": "PV and battery energy management", "year": 2025, "abstract": abstract}]
    )
    workbook = load_workbook(BytesIO(payload), read_only=True, data_only=True)
    try:
        exported_abstract = workbook["Ranked Papers"]["P2"].value
    finally:
        workbook.close()

    assert "self consumption" in exported_abstract
    assert "\nA second line remains intact." in exported_abstract
    assert "\tTabbed text is supported." in exported_abstract
    assert "\x02" not in exported_abstract


def test_xlsx_export_accepts_empty_library() -> None:
    payload = export_xlsx([])
    workbook = load_workbook(BytesIO(payload), read_only=True)
    try:
        assert workbook.sheetnames == ["Ranked Papers"]
    finally:
        workbook.close()
