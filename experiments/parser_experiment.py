from backend.ingestion.pdf_parser import PDFParser


parser = PDFParser()

doc = parser.parse("tests/fixtures/simple.pdf")
doc.save_as_json("tests/jsons/simple.json")

