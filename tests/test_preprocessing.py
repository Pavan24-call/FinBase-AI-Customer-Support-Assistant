"""Unit tests for PDF text cleaning and preprocessing."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.services.preprocessing import clean_text, preprocess_pages


def test_clean_text_preserves_financial_values_and_fixes_rupee_box():
    raw = (
        "Minimum deposit is □1,000.\n"
        "Max deposit is I50,00,000 via IMPS under ISO 27001.\n"
        "Interest rate is **8.00%** p.a.\n"
        "GST is 18%.\n"
        "• [Section 1: Overview](#section-1)"
    )
    cleaned = clean_text(raw)
    assert "₹1,000" in cleaned
    assert "₹50,00,000" in cleaned
    assert "IMPS" in cleaned
    assert "ISO 27001" in cleaned
    assert "**" not in cleaned
    assert "8.00%" in cleaned
    assert "18%" in cleaned
    assert "#section-1" not in cleaned


def test_clean_text_joins_hyphenated_words_and_removes_page_numbers():
    raw = "The fore-\nclosure fee applies before 24 months.\nPage 2 of 10"
    cleaned = clean_text(raw)
    assert "foreclosure fee" in cleaned
    assert "Page 2 of 10" not in cleaned


def test_preprocess_pages_removes_repeated_headers():
    pages = [
        {
            "text": (
                "FinBase Official Policy\n"
                "Section 1: Overview\n"
                f"Unique body sentence for page {i + 1}.\n"
                f"Second detail line for page {i + 1}.\n"
                "Confidential Internal Copy"
            ),
            "metadata": {"source": "a.pdf", "page": i + 1, "category": "test"},
        }
        for i in range(4)
    ]
    cleaned = preprocess_pages(pages)
    assert len(cleaned) == 4
    for i, p in enumerate(cleaned):
        assert "FinBase Official Policy" not in p["text"]
        assert "Confidential Internal Copy" not in p["text"]
        assert f"Unique body sentence for page {i + 1}." in p["text"]
