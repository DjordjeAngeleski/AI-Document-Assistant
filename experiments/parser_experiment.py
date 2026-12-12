from backend.ingestion.pdf_parser import PDFParser


def main() -> None:
    parser = PDFParser()

    doc = parser.parse("tests/fixtures/simple.pdf")
    doc.save_as_json("tests/jsons/simple.json")


if __name__ == "__main__":
    main()
