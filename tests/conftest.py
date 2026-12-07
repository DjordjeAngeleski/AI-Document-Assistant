from pathlib import Path
import pytest
from backend.ingestion.pdf_parser import PDFParser


@pytest.fixture(scope="session")
def parser():
    return PDFParser()


@pytest.fixture(scope="session")
def fixtures_dir():
    return Path(__file__).resolve().parent / "fixtures"