"""Unit tests for section-aware chunking and metadata preservation."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.services.chunking import chunk_pages


def test_chunk_pages_preserves_section_heading_and_metadata():
    pages = [
        {
            "text": (
                "Section 21: Master Schedule of Personal Loan Fees\n\n"
                "Foreclosure charge before 24 months is 3% of outstanding principal plus 18% GST. "
                "Clause reference: PL-POL-21."
            ),
            "metadata": {
                "source": "sample_5.pdf",
                "category": "personal_loans",
                "category_label": "Personal Loans",
                "page": 21,
                "effective_date": "October 1, 2026",
                "file_hash": "abc123",
            },
        }
    ]

    chunks = chunk_pages(pages, chunk_size=700, chunk_overlap=100)
    assert len(chunks) == 1
    meta = chunks[0]["metadata"]
    assert meta["source"] == "sample_5.pdf"
    assert meta["page"] == 21
    assert meta["section"] == "Section 21: Master Schedule of Personal Loan Fees"
    assert meta["policy_ref"] == "PL-POL-21"
    assert "3%" in chunks[0]["text"]


def test_chunk_pages_deduplicates_exact_repeated_chunks():
    text = "Section 1: Rules\n\nStandard operational clause text repeated across pages."
    pages = [
        {"text": text, "metadata": {"source": "sample_1.pdf", "category": "fd", "page": 1}},
        {"text": text, "metadata": {"source": "sample_1.pdf", "category": "fd", "page": 2}},
    ]
    chunks = chunk_pages(pages)
    assert len(chunks) == 1
