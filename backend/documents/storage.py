
from pathlib import Path
from typing import BinaryIO
from uuid import UUID

from pypdf import PdfReader
from pypdf.errors import PyPdfError


class InvalidPDFError(ValueError):
    pass


class FileTooLargeError(ValueError):
    pass


class PDFStorage:

    COPY_BUFFER_SIZE = 1024 * 1024

    def __init__(
        self,
        upload_dir: Path,
        max_file_size: int,
        max_pages: int,
    ) -> None:
        self.upload_dir = upload_dir
        self.max_file_size = max_file_size
        self.max_pages = max_pages

    def initialize(self) -> None:
        self.upload_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    def path_for(self, document_id: str) -> Path:
        safe_id = UUID(document_id)
        return self.upload_dir / f"{safe_id}.pdf"

    def save(
        self,
        document_id: str,
        source: BinaryIO,
    ) -> int:

        path = self.path_for(document_id)
        file_size = 0

        source.seek(0)
        destination = path.open("xb")

        try:
            with destination:
                while chunk := source.read(self.COPY_BUFFER_SIZE):
                    file_size += len(chunk)

                    if file_size > self.max_file_size:
                        raise FileTooLargeError(
                            "PDF exceeds the maximum file size"
                        )

                    destination.write(chunk)

            self._validate_pdf(path)

            return file_size

        except Exception:
            path.unlink(missing_ok=True)
            raise

    def _validate_pdf(self, path: Path) -> None:
        with path.open("rb") as file:
            if file.read(5) != b"%PDF-":
                raise InvalidPDFError("Invalid PDF signature")

            file.seek(0)

            try:
                reader = PdfReader(file, strict=False)

                if reader.is_encrypted:
                    raise InvalidPDFError(
                        "Encrypted PDFs are not supported"
                    )

                page_count = len(reader.pages)

            except PyPdfError as exc:
                raise InvalidPDFError(
                    "PDF cannot be read"
                ) from exc

        if page_count == 0:
            raise InvalidPDFError("PDF has no pages")

        if page_count > self.max_pages:
            raise InvalidPDFError(
                f"PDF exceeds the limit of {self.max_pages} pages"
            )

    def delete(self, document_id: str) -> None:
        self.path_for(document_id).unlink(missing_ok=True)
