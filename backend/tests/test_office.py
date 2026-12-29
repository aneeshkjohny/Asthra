import docx
import openpyxl
from test_formats import read


def test_docx_keeps_header_and_order(client, dirs):
    d = docx.Document()
    d.sections[0].header.paragraphs[0].text = "CONFIDENTIAL HEADER"
    d.add_paragraph("before")
    d.add_table(rows=1, cols=2).rows[0].cells[0].text = "in-table"
    d.add_paragraph("after")
    d.save(dirs["root"] / "a.docx")
    text = read(dirs["root"] / "a.docx", "a.docx")
    positions = [text.index(s) for s in ("CONFIDENTIAL HEADER", "before", "in-table", "after")]
    assert positions == sorted(positions)


def test_xlsx_formula_without_saved_value_is_shown(client, dirs):
    wb = openpyxl.Workbook()
    wb.active.append([2, 3])
    wb.active.append(["TOTAL", "=A1*B1"])
    wb.save(dirs["root"] / "a.xlsx")
    text = read(dirs["root"] / "a.xlsx", "a.xlsx")
    assert "TOTAL | =A1*B1 (not calculated)" in text
