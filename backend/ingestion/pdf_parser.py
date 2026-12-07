from docling.document_converter import DocumentConverter
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import (
    PdfPipelineOptions,
    RapidOcrOptions,
)
from docling.document_converter import PdfFormatOption
from docling.datamodel.pipeline_options import TesseractCliOcrOptions

pipeline_options = PdfPipelineOptions()
pipeline_options.do_ocr = True

pipeline_options.ocr_options = TesseractCliOcrOptions(
    lang=["eng"],
    force_full_page_ocr=True,
    tesseract_cmd=r"C:\Program Files\Tesseract-OCR\tesseract.exe",
)

converter = DocumentConverter(
    format_options={
        InputFormat.PDF: PdfFormatOption(
            pipeline_options=pipeline_options
        )
    }
)

result = converter.convert("tests/fixtures/scanned.pdf")
doc = result.document

doc.save_as_json("scanned_tesseract.json")

