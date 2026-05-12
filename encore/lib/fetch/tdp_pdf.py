"""TDP / SRP / agency-PDF field extractor.

When the SE uploads a Transit Development Plan, Short-Range Plan, or
other agency-published PDF, this module pulls scalar values via the
regex patterns declared in field_schema.py.

PDF text extraction is performed once at upload time (using pdfplumber
via the MCP server's bash tool); the cached plain-text is passed to
`extract_field_from_pdf`.
"""
from __future__ import annotations

import re
from typing import Any, Optional


def extract_field_from_pdf(pdf_text: str, pattern: str) -> Optional[Any]:
    """Run one regex pattern against the PDF text and return the parsed value.

    The pattern must capture exactly one group (the number). The function
    parses commas, decimals, and percent signs.
    """
    m = re.search(pattern, pdf_text, re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    raw = m.group(1).strip().replace(",", "").replace("$", "")
    if raw.endswith("%"):
        raw = raw[:-1]
    try:
        v = float(raw)
        if v.is_integer():
            return int(v)
        return v
    except ValueError:
        return None


def extract_text_from_pdf(path: str) -> str:
    """Extract all text from a PDF, page by page, joined with form-feeds.

    Requires pdfplumber. If the import fails (sandbox without pdfplumber),
    returns an empty string and the caller falls back to "ask the SE".
    """
    try:
        import pdfplumber  # type: ignore
    except ImportError:
        return ""

    chunks = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            chunks.append(page.extract_text() or "")
    return "\f".join(chunks)
