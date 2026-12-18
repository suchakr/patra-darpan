"""Physical PDF ranges: model input must not depend on printed pagination."""

from __future__ import annotations

import io
import re
from typing import Any

from pypdf import PdfReader, PdfWriter


PAGE_INPUT_VERSION = "physical-pdf-range.v1"
PAGE_MARKER = re.compile(r"<!-- pdf-page:\s*(\d+)\s*-->")


def read_pdf(pdf_bytes: bytes, expected_pages: int) -> PdfReader:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    if expected_pages < 1 or len(reader.pages) != expected_pages:
        raise ValueError(f"PDF page-count mismatch: expected {expected_pages}, actual {len(reader.pages)}")
    return reader


def slice_pdf(reader: PdfReader, start: int, end: int) -> bytes:
    """Return only the 1-based inclusive physical range; never copy page labels."""
    if not 1 <= start <= end <= len(reader.pages):
        raise ValueError(f"Invalid PDF page range: {start}-{end}")
    writer = PdfWriter()
    for index in range(start - 1, end):
        writer.add_page(reader.pages[index])
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def page_content_error(text: str, start: int, end: int) -> str | None:
    """Require an ordered marker and substantive transcription for every page."""
    markers = list(PAGE_MARKER.finditer(text))
    if [int(m.group(1)) for m in markers] != list(range(start, end + 1)):
        return f"PDF page markers must enumerate physical source positions {start}-{end} exactly once, in order."
    if text[:markers[0].start()].strip():
        return "Transcription must start with its first PDF page marker."
    for index, marker in enumerate(markers):
        body = text[marker.end():markers[index + 1].start() if index + 1 < len(markers) else len(text)]
        # A genuinely blank source page must be explicitly acknowledged.
        if body.strip() == "<!-- blank-page -->":
            continue
        body = re.sub(r"<!--.*?-->", "", body, flags=re.S).replace("<<<CONTINUE>>>", "")
        if not any(c.isalnum() for c in body):
            return f"No transcribed content for PDF page {marker.group(1)}."
    return None


def validate_page_input(value: Any, start: int, end: int) -> bool:
    return isinstance(value, dict) and (
        value.get("version") == PAGE_INPUT_VERSION
        and value.get("source_page_start") == start
        and value.get("source_page_end") == end
        and value.get("input_page_count") == end - start + 1
        and value.get("page_numbering") == "physical-1-based"
        and all(isinstance(value.get(key), str) and re.fullmatch(r"[0-9a-f]{64}", value[key])
                for key in ("source_pdf_sha256", "input_pdf_sha256"))
    )
