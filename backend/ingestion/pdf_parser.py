from docling.document_converter import DocumentConverter
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions 
from docling.document_converter import PdfFormatOption
from docling.datamodel.pipeline_options import TesseractCliOcrOptions
from docling.datamodel.pipeline_options import HeadingHierarchyOptions
from docling.datamodel.base_models import ConversionStatus
from docling_core.types.doc import DoclingDocument
from backend.config import resolve_tesseract_path
from pathlib import Path

class PDFParser:
    def __init__(self):
        pipeline_options = PdfPipelineOptions()
        pipeline_options.do_ocr = True
        pipeline_options.heading_hierarchy_options = HeadingHierarchyOptions(
            enabled=True
        )

        pipeline_options.ocr_options = TesseractCliOcrOptions(
            lang=["eng"],
            force_full_page_ocr=False,
            tesseract_cmd=resolve_tesseract_path()
        )
        self.pipeline_options = pipeline_options
        self.converter = self._create_converter(pipeline_options)

    def _create_converter(self, pipeline_options: PdfPipelineOptions) -> DocumentConverter:
        return DocumentConverter(
            allowed_formats=[InputFormat.PDF],
            format_options={
                InputFormat.PDF: PdfFormatOption(
                    pipeline_options=pipeline_options
                )
            }
        )
    
    def _validate_pdf(self, file_path: str | Path) -> None:
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {file_path}")
        if path.suffix.lower() != ".pdf":
            raise ValueError(f"Invalid file format: {path.suffix}. Expected a PDF file.")
 
    def parse(self, file_path: str):
        self._validate_pdf(file_path)
        result = self.converter.convert(
            Path(file_path),
            raises_on_error=False
        )

        if result.status != ConversionStatus.SUCCESS:
            raise RuntimeError(f"Failed to convert PDF: {result.status.value}, Errors: {result.errors}" )
        
        return result.document

print(resolve_tesseract_path())