import os
import shutil
from pathlib import Path
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def resolve_tesseract_path() -> str:
    load_dotenv(PROJECT_ROOT / ".env")
    configured_path = os.getenv("TESSERACT_PATH", "").strip()

    if configured_path:
        executable = shutil.which(configured_path)

        if executable:
            return executable

        raise RuntimeError(
            f"Invalid TESSERACT_PATH: {configured_path}. "
            "Check your .env configuration."
        )

    executable = shutil.which("tesseract")

    if executable:
        return executable

    raise RuntimeError(
        "Tesseract executable not found. "
        "Install Tesseract and add it to PATH, "
        "or configure TESSERACT_PATH in the .env file."
    )