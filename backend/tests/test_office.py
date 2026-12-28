import docx
import openpyxl


def test_docx_keeps_header_and_order(client, dirs):
    from app import ingest
    d = docx.Document()
    d.sections[0].header.paragraphs[0].text = "CONFIDENTIAL HEADER"
    d.add_paragraph("before")
    d.add_table(rows=1, cols=2).rows[0].cells[0].text = "in-table"
    d.add_paragraph("after")
    d.save(dirs["root"] / "a.docx")
    text = ingest.extract_text(str(dirs["root"] / "a.docx"), "a.docx")
    positions = [text.index(s) for s in ("CONFIDENTIAL HEADER", "before", "in-table", "after")]
    assert positions == sorted(positions)


def test_xlsx_formula_without_saved_value_is_shown(client, dirs):
    from app import ingest
    wb = openpyxl.Workbook()
    wb.active.append([2, 3])
    wb.active.append(["TOTAL", "=A1*B1"])
    wb.save(dirs["root"] / "a.xlsx")
    text = ingest.extract_text(str(dirs["root"] / "a.xlsx"), "a.xlsx")
    assert "TOTAL | =A1*B1 (not calculated)" in text
