"""Clean extracted PDF text while keeping financial numbers, headings, and rules intact."""

import re
from collections import Counter
from typing import List, Dict, Any

# Patterns that usually represent section or subsection headings in policy PDFs
HEADING_PATTERN = re.compile(
    r"^(section\s+\d+[:.\s\-]|section\s+[A-Z]+-\d+|(\d+\.)+\d*\s+[A-Z]|FAQ\b|Q\d+[:.\s]|appendix\b)",
    re.IGNORECASE,
)

PAGE_NUMBER_PATTERN = re.compile(
    r"^(page\s+\d+(\s+of\s+\d+)?|\d+\s*/\s*\d+)$",
    re.IGNORECASE,
)

# Markdown-style Table of Contents lines such as: • [Section 1: ...](#section-1)
TOC_LINE_PATTERN = re.compile(
    r"^[•\-\*]?\s*\[Section\s+\d+[^\]]*\]\(#section-\d+\)\s*$",
    re.IGNORECASE,
)


def _fix_currency_symbols(text: str) -> str:
    """Fix common PDF glyph artifacts for the Indian Rupee symbol without altering digits."""
    text = text.replace("\uf0b7", "- ")
    text = text.replace("\u20b9 ", "₹")
    # Missing Rupee glyph extracted as a replacement box right before digits
    text = re.sub(r"[\ufffd□■]\s*(?=\d)", "₹", text)
    # In the FinBase PDFs, the Rupee symbol (₹) is rendered as capital 'I' right before a digit
    # (e.g. I1,000 -> ₹1,000, I5,00,000 -> ₹5,00,000, I1.5L -> ₹1.5L).
    # Using word boundary keeps words like ISO, IMPS, ID, ITR untouched.
    text = re.sub(r"\bI(?=\d)", "₹", text)
    return text


def _strip_markdown_noise(text: str) -> str:
    """Remove literal markdown asterisks/backticks that leaked into PDF text."""
    text = text.replace("**", "")
    text = text.replace("`", "")
    return text


def _normalize_whitespace(line: str) -> str:
    """Collapse repeated spaces and tabs inside a single line."""
    line = line.replace("\u00a0", " ").replace("\t", " ")
    return re.sub(r"[ ]{2,}", " ", line).strip()


def _is_heading_or_table_line(line: str) -> bool:
    """Check if a line should stay on its own instead of being merged with the previous line."""
    if not line:
        return False
    if HEADING_PATTERN.match(line):
        return True
    if line.startswith(("-", "*", "•", "[Extracted Table Data]")):
        return True
    if "|" in line:
        return True
    if len(line) < 60 and line.isupper():
        return True
    return False


def clean_text(raw_text: str, repeated_lines: set[str] | None = None) -> str:
    """Clean one page's text while keeping paragraphs, headings, and numbers accurate."""
    if not raw_text:
        return ""

    repeated_lines = repeated_lines or set()
    text = _fix_currency_symbols(raw_text)
    text = _strip_markdown_noise(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Join words hyphenated across line breaks (e.g. "fore-\nclosure" -> "foreclosure")
    text = re.sub(r"([A-Za-z])-\n([a-z])", r"\1\2", text)

    cleaned_lines: List[str] = []
    for raw_line in text.split("\n"):
        line = _normalize_whitespace(raw_line)
        if not line:
            cleaned_lines.append("")
            continue
        if PAGE_NUMBER_PATTERN.match(line):
            continue
        if TOC_LINE_PATTERN.match(line):
            continue
        if line.lower() == "table of contents":
            continue
        if line in repeated_lines:
            continue
        cleaned_lines.append(line)

    # Rebuild paragraphs so sentences broken by PDF wrapping stay together
    paragraphs: List[str] = []
    buffer = ""

    for line in cleaned_lines:
        if not line:
            if buffer:
                paragraphs.append(buffer)
                buffer = ""
            continue

        if _is_heading_or_table_line(line):
            if buffer:
                paragraphs.append(buffer)
                buffer = ""
            paragraphs.append(line)
            continue

        if not buffer:
            buffer = line
        elif buffer.endswith((".", ":", "?", "!", ";")):
            paragraphs.append(buffer)
            buffer = line
        else:
            buffer = f"{buffer} {line}"

    if buffer:
        paragraphs.append(buffer)

    return "\n\n".join(paragraphs).strip()


def _find_repeated_headers_footers(pages: List[Dict[str, Any]]) -> set[str]:
    """Identify short lines that appear identically on the top/bottom of many pages."""
    if len(pages) < 4:
        return set()

    counts: Counter[str] = Counter()
    for page in pages:
        lines = [_normalize_whitespace(ln) for ln in page["text"].splitlines() if ln.strip()]
        # Skip very short pages so body lines are never mistaken for headers/footers
        if len(lines) < 5:
            continue
        edge_lines = set(lines[:2] + lines[-2:])
        for line in edge_lines:
            if 5 <= len(line) <= 90:
                counts[line] += 1

    min_occurrences = max(3, int(len(pages) * 0.6))
    return {line for line, count in counts.items() if count >= min_occurrences}


def preprocess_pages(pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Clean a list of extracted PDF page records, removing repeated headers/footers per PDF."""
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for page in pages:
        source = page["metadata"]["source"]
        grouped.setdefault(source, []).append(page)

    cleaned_pages: List[Dict[str, Any]] = []
    for source, doc_pages in grouped.items():
        repeated = _find_repeated_headers_footers(doc_pages)
        for page in doc_pages:
            text = clean_text(page["text"], repeated_lines=repeated)
            if not text:
                continue
            cleaned_pages.append(
                {
                    "text": text,
                    "metadata": dict(page["metadata"]),
                }
            )

    return cleaned_pages
