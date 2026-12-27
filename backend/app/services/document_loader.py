"""Load PDF documents and extract page text (including tables) using PyMuPDF."""

import hashlib
import re
from pathlib import Path
from typing import List, Dict, Any

import pymupdf

from app.config import DATA_DIR, DOCUMENT_CATEGORIES, CATEGORY_LABELS


def compute_file_hash(file_path: Path) -> str:
    """Return the SHA-256 hash of a file so we can skip unchanged PDFs."""
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for block in iter(lambda: f.read(8192), b""):
            sha256.update(block)
    return sha256.hexdigest()


def _format_table(rows: List[List[Any]]) -> str:
    """Convert extracted table rows into readable text that keeps column labels paired."""
    cleaned_rows = []
    for row in rows:
        cells = [
            re.sub(r"\s+", " ", str(cell)).strip() if cell is not None else ""
            for cell in row
        ]
        if any(cells):
            cleaned_rows.append(cells)

    if not cleaned_rows:
        return ""

    headers = cleaned_rows[0]
    lines = []

    # Turn data rows into "Header: Value" pairs when headers look valid
    if len(cleaned_rows) > 1 and sum(1 for h in headers if h) >= 2:
        for row in cleaned_rows[1:]:
            pairs = []
            for idx, value in enumerate(row):
                if not value:
                    continue
                header = headers[idx] if idx < len(headers) and headers[idx] else f"Col {idx + 1}"
                pairs.append(f"{header}: {value}")
            if pairs:
                lines.append(" | ".join(pairs))
    else:
        for row in cleaned_rows:
            lines.append(" | ".join(cell for cell in row if cell))

    return "\n".join(lines)


def _extract_tables_text(page: pymupdf.Page) -> str:
    """Extract tables from a page using PyMuPDF's table finder if available."""
    if not hasattr(page, "find_tables"):
        return ""

    try:
        table_finder = page.find_tables()
        formatted_tables = []
        for table in table_finder.tables:
            extracted = table.extract()
            table_text = _format_table(extracted)
            if table_text:
                formatted_tables.append(table_text)
        return "\n\n".join(formatted_tables)
    except Exception:
        # Some PDF pages have unusual drawing layers; fall back to normal text
        return ""


def _detect_effective_date(first_page_text: str) -> str:
    """Try to read an effective date from the opening page of a policy PDF."""
    match = re.search(
        r"effective\s+date\s*[:\-]?\s*([A-Za-z0-9,\s]+\d{4})",
        first_page_text,
        re.IGNORECASE,
    )
    if match:
        return re.sub(r"\s+", " ", match.group(1)).strip(" .")
    return ""


def load_pdf(file_path: Path) -> List[Dict[str, Any]]:
    """Read a single PDF and return one record per non-empty page."""
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"PDF file not found: {file_path}")

    filename = file_path.name
    category = DOCUMENT_CATEGORIES.get(filename, "general")
    category_label = CATEGORY_LABELS.get(category, category.replace("_", " ").title())
    file_hash = compute_file_hash(file_path)

    pages: List[Dict[str, Any]] = []
    effective_date = ""

    with pymupdf.open(file_path) as doc:
        total_pages = len(doc)
        for page_index, page in enumerate(doc):
            raw_text = page.get_text("text") or ""
            if page_index == 0:
                effective_date = _detect_effective_date(raw_text)

            table_text = _extract_tables_text(page)
            combined_text = raw_text.strip()
            if table_text:
                combined_text = f"{combined_text}\n\n[Extracted Table Data]\n{table_text}"

            if not combined_text.strip():
                continue

            pages.append(
                {
                    "text": combined_text,
                    "metadata": {
                        "source": filename,
                        "category": category,
                        "category_label": category_label,
                        "page": page_index + 1,
                        "total_pages": total_pages,
                        "effective_date": effective_date,
                        "file_hash": file_hash,
                    },
                }
            )

    return pages


def load_all_pdfs(data_dir: Path = DATA_DIR) -> List[Dict[str, Any]]:
    """Load all PDF files inside the data directory in sorted filename order."""
    data_dir = Path(data_dir)
    if not data_dir.exists():
        raise FileNotFoundError(f"Data directory not found: {data_dir}")

    pdf_files = sorted(data_dir.glob("*.pdf"))
    if not pdf_files:
        return []

    all_pages: List[Dict[str, Any]] = []
    for pdf_path in pdf_files:
        all_pages.extend(load_pdf(pdf_path))

    return all_pages
