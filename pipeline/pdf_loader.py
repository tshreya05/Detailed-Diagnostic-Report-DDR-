from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict

import fitz
import pdfplumber


logger = logging.getLogger(__name__)


class PDFLoader:
    """Loads PDF files and exposes text/image-capable handles."""

    def load(self, pdf_path: Path) -> Dict[str, object]:
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        logger.info("Loading PDF: %s", pdf_path)
        fitz_doc = fitz.open(pdf_path)
        plumber_doc = pdfplumber.open(pdf_path)
        return {"path": pdf_path, "fitz": fitz_doc, "plumber": plumber_doc}

    @staticmethod
    def close(handle: Dict[str, object]) -> None:
        try:
            handle["fitz"].close()
        finally:
            handle["plumber"].close()
