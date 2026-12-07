import pytest
from docling_core.types.doc import SectionHeaderItem


def test_simple_pdf(parser, fixtures_dir):
    doc = parser.parse(fixtures_dir / "simple.pdf")

    assert len(doc.pages) == 1
    assert len(doc.texts) == 4
    assert doc.texts[0].text == "Office Visitor Policy"

    assert "eight hours" in doc.texts[-1].text


def test_multipage_pdf(parser, fixtures_dir):
    doc = parser.parse(fixtures_dir / "multipage.pdf")

    assert list(sorted(doc.pages)) == [1, 2, 3, 4, 5]

    travel = next(
        item for item in doc.texts
        if "EUR 85 per night" in item.text
    )

    assert travel.prov[0].page_no == 2


def test_formatted_pdf(parser, fixtures_dir):
    doc = parser.parse(fixtures_dir / "formatted.pdf")

    headings = [
        (item.text, item.level)
        for item in doc.texts
        if isinstance(item, SectionHeaderItem)
    ]

    assert headings == [
        ("Remote Work Handbook", 1),
        ("Eligibility", 2),
        ("Required equipment", 2),
        ("Request procedure", 2),
        ("Technical note", 2),
    ]


def test_multicolumn_pdf(parser, fixtures_dir):
    doc = parser.parse(fixtures_dir / "multicolumn.pdf")

    headings = [
        item.text
        for item, _ in doc.iterate_items()
        if isinstance(item, SectionHeaderItem)
    ]

    assert headings == [
        "Operations Bulletin",
        "Warehouse operations",
        "Delivery schedule",
        "Stock replenishment",
        "Customer relations",
        "Returns policy",
        "Quality monitoring",
    ]


def test_scanned_pdf(parser, fixtures_dir):
    doc = parser.parse(fixtures_dir / "scanned.pdf")

    text = " ".join(item.text for item in doc.texts)

    assert "Maintenance Inspection Record" in text
    assert "18 November 2026" in text
    assert "MT-7842" in text
    assert "The ventilation system in Building B was inspected" in text
    assert "15 December 2026" in text
    assert "18 February 2027" in text
    assert "Alex Morgan" in text


def test_table_pdf(parser, fixtures_dir):
    doc = parser.parse(fixtures_dir / "table.pdf")

    assert len(doc.tables) == 1

    table = doc.tables[0].data

    assert table.num_rows == 7
    assert table.num_cols == 5

    grid = [
        [cell.text for cell in row]
        for row in table.grid
    ]

    assert grid == [
        ["Item ID", "Description", "Quantity", "Unit price", "Total"],
        ["EQ-101", "Laptop stand", "12", "35.00", "420.00"],
        ["EQ-102", "USB-C hub", "8", "49.50", "396.00"],
        ["EQ-103", "Office monitor", "5", "180.00", "900.00"],
        ["EQ-104", "Wireless mouse", "20", "18.00", "360.00"],
        ["EQ-105", "Headset", "10", "42.00", "420.00"],
        ["", "Grand total", "55", "", "2496.00"],
    ]


def test_empty_page_pdf(parser, fixtures_dir):
    doc = parser.parse(fixtures_dir / "empty_page.pdf")

    assert set(doc.pages) == {1, 2, 3}

    occupied_pages = {
        prov.page_no
        for item in doc.texts
        for prov in item.prov
    }

    assert occupied_pages == {1, 3}


def test_missing_file(parser, tmp_path):
    with pytest.raises(FileNotFoundError):
        parser.parse(tmp_path / "missing.pdf")


def test_invalid_format(parser, tmp_path):
    file = tmp_path / "invalid.txt"
    file.write_text("Not a PDF", encoding="utf-8")

    with pytest.raises(ValueError):
        parser.parse(file)


def test_corrupted_pdf(parser, tmp_path):
    file = tmp_path / "corrupted.pdf"
    file.write_bytes(b"%PDF-1.7\nInvalid PDF content")

    with pytest.raises(RuntimeError):
        parser.parse(file)
