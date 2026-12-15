import io
import zipfile

import pymupdf

MAX_FILE_MB = 25
MAX_PAGES = 100
MIN_TEXT_CHARS = 100

# Extra settings for the new file types
MAX_WORDS = 100000           # total words across the whole document
WORDS_PER_PART = 500         # size of one "part" for Word and text files
MAX_ZIP_UNCOMPRESSED_MB = 200  # guards against "zip bomb" files
MAX_ZIP_ENTRIES = 5000

SUPPORTED_EXTENSIONS = ["pdf", "docx", "pptx", "txt", "md"]
KIND_LABELS = {
    "pdf": "PDF",
    "docx": "Word",
    "pptx": "PowerPoint",
    "txt": "Text",
    "md": "Markdown",
}


def _extract_pdf(file_bytes):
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
                "unit": "page",
                "text": page.get_text(
                    "text",
                    sort=True
                ).strip()
            }
            for number, page in enumerate(doc, start=1)
        ]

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
                "unit": page.get("unit", "page"),
                "filename": filename,
            })

            if start + CHUNK_WORDS >= len(words):
                break

    return chunks


# ==========================================
# OTHER FILE TYPES
# ==========================================

def _check_zip(file_bytes, required_name):
    """Check an Office file is a safe, genuine zip before opening it."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(file_bytes))
    except zipfile.BadZipFile:
        raise ValueError("This file is damaged or is not a real Office file.")

    with archive:
        entries = archive.infolist()

        if len(entries) > MAX_ZIP_ENTRIES:
            raise ValueError("This file contains too many internal parts.")

        total = sum(entry.file_size for entry in entries)
        if total > MAX_ZIP_UNCOMPRESSED_MB * 1024 * 1024:
            raise ValueError("This file expands to an unsafe size.")

        if any(entry.flag_bits & 0x1 for entry in entries):
            raise ValueError("Password-protected files are not supported.")

        if required_name not in archive.namelist():
            raise ValueError("This file is not the type its name suggests.")


def _split_into_parts(text):
    """Cut long text into numbered parts so references stay useful."""
    words = text.split()

    return [
        {
            "page": number,
            "unit": "part",
            "text": " ".join(words[start:start + WORDS_PER_PART]),
        }
        for number, start in enumerate(
            range(0, len(words), WORDS_PER_PART),
            start=1
        )
    ]


def _extract_docx(file_bytes):
    _check_zip(file_bytes, "word/document.xml")

    from docx import Document
    from docx.table import Table

    document = Document(io.BytesIO(file_bytes))
    lines = []

    for block in document.iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                lines.append(" | ".join(c.text.strip() for c in row.cells))
        else:
            lines.append(block.text)

    return _split_into_parts("\n".join(lines))


def _extract_pptx(file_bytes):
    _check_zip(file_bytes, "ppt/presentation.xml")

    from pptx import Presentation

    presentation = Presentation(io.BytesIO(file_bytes))

    if len(presentation.slides) > MAX_PAGES:
        raise ValueError(
            f"This presentation has {len(presentation.slides)} slides. "
            f"The limit is {MAX_PAGES}."
        )

    slides = []

    for number, slide in enumerate(presentation.slides, start=1):
        lines = []

        for shape in slide.shapes:
            if shape.has_text_frame:
                lines.append(shape.text_frame.text)
            if getattr(shape, "has_table", False) and shape.has_table:
                for row in shape.table.rows:
                    lines.append(
                        " | ".join(c.text.strip() for c in row.cells)
                    )

        if slide.has_notes_slide:
            lines.append(slide.notes_slide.notes_text_frame.text)

        slides.append({
            "page": number,
            "unit": "slide",
            "text": "\n".join(lines).strip(),
        })

    return slides


def _extract_text(file_bytes):
    if b"\x00" in file_bytes[:8192]:
        raise ValueError("This does not look like a plain text file.")

    try:
        text = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Text files must be saved as UTF-8.")

    return _split_into_parts(text)


def extract_pages(file_bytes, filename=""):
    """Read a supported file and return numbered pages, slides or parts."""

    if not file_bytes:
        raise ValueError("This file is empty.")

    if len(file_bytes) > MAX_FILE_MB * 1024 * 1024:
        raise ValueError(f"The file is larger than {MAX_FILE_MB} MB.")

    kind = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""

    if kind not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            "Unsupported file type. Please upload a PDF, Word (.docx), "
            "PowerPoint (.pptx), .txt or .md file."
        )

    try:
        if kind == "pdf":
            if not file_bytes.startswith(b"%PDF-"):
                raise ValueError("This file is not a real PDF.")
            pages = _extract_pdf(file_bytes)
        elif kind == "docx":
            pages = _extract_docx(file_bytes)
        elif kind == "pptx":
            pages = _extract_pptx(file_bytes)
        else:
            pages = _extract_text(file_bytes)
    except ValueError:
        raise
    except Exception:
        raise ValueError("This file could not be read. It may be damaged.")

    total_chars = sum(len(p["text"]) for p in pages)

    if total_chars < MIN_TEXT_CHARS:
        raise ValueError(
            "Very little text was found. The file may be scanned, "
            "image-only or blank."
        )

    if sum(len(p["text"].split()) for p in pages) > MAX_WORDS:
        raise ValueError(
            f"This document is too long. The limit is {MAX_WORDS:,} words."
        )

    return pages
