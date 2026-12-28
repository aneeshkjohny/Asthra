def test_markers_are_removed(client):
    from app.controllers.chat import _clean_ocr
    raw = "title [10, 20, 30, 40]\nAnnual Report\ntext[[1, 2, 3, 4]] Body line"
    assert _clean_ocr(raw) == "Annual Report\nBody line"


def test_real_content_is_kept(client):
    from app.controllers.chat import _clean_ocr
    raw = "Vector v = [1, 2, 3, 4] per the table [5, 6, 7, 8]"
    assert _clean_ocr(raw) == raw
