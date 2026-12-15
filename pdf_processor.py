import pymupdf

MAX_FILE_MB = 10
MAX_PAGES = 50
MIN_TEXT_CHARS = 100


def extract_pages(file_bytes):
    """Return [{"page": 1, "text": "..."}, ...] or raise ValueError."""

    if not file_bytes:
        raise ValueError("This file is empty.")

    if len(file_bytes) > MAX_FILE_MB * 1024 * 1024:
        raise ValueError(f"The file is larger than {MAX_FILE_MB} MB.")

    try:
        doc = pymupdf.open(stream=file_bytes, filetype="pdf")
    except Exception:
        raise ValueError("This PDF could not be opened. It may be damaged.")

    with doc:
        if not doc.is_pdf:
            raise ValueError("This file is not a real PDF.")

        if doc.needs_pass:
            raise ValueError("Password-protected PDFs are not supported.")

        if doc.page_count > MAX_PAGES:
            raise ValueError(
                f"This PDF has {doc.page_count} pages. The limit is {MAX_PAGES}."
            )

        pages = [
            {
                "page": number,
                "text": page.get_text(
                    "text",
                    sort=True
                ).strip()
            }
            for number, page in enumerate(doc, start=1)
        ]

    if sum(len(p["text"]) for p in pages) < MIN_TEXT_CHARS:
        raise ValueError(
            "Very little text was found. This may be a scanned or blank PDF."
        )

    return pages


CHUNK_WORDS = 250
OVERLAP_WORDS = 40


def chunk_pages(pages, filename):
    """Split each page into overlapping chunks that remember their source."""

    chunks = []
    step = CHUNK_WORDS - OVERLAP_WORDS

    for page in pages:
        words = page["text"].split()

        for start in range(0, len(words), step):
            chunks.append({
                "text": " ".join(
                    words[start:start + CHUNK_WORDS]
                ),
                "page": page["page"],
                "filename": filename,
            })

            if start + CHUNK_WORDS >= len(words):
                break

    return chunks
# ==========================================
# ADDITIONAL FILE FORMAT SUPPORT
# ==========================================

import io
import csv
from pathlib import Path
from docx import Document
from pptx import Presentation
from PIL import Image
from google import genai
from google.genai import types


SUPPORTED_TYPES = [
    "pdf", "docx", "txt", "md",
    "pptx", "csv",
    "jpg", "jpeg", "png", "webp"
]

FILE_LIMITS = 
