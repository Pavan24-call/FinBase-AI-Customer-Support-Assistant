"""Unit tests for category detection, citation building, and follow-up rewriting."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.services.retriever import build_citations, detect_category
from app.services.memory import rewrite_follow_up_query


def test_detect_category_single_match():
    assert detect_category("What is the foreclosure charge on a personal loan?") == "personal_loans"
    assert detect_category("What is the UPI limit after PIN reset?") == "payments_upi"
    assert detect_category("What documents are required for Video KYC?") == "kyc_security"


def test_detect_category_ambiguous_returns_none():
    # Mentions both FD and personal loan -> should not force a single filter
    assert detect_category("Can I take a personal loan against my fixed deposit?") is None


def test_build_citations_deduplicates_same_source_page_section():
    chunks = [
        {
            "text": "Foreclosure charge is 3% plus GST.",
            "score": 0.89,
            "metadata": {
                "source": "sample_5.pdf",
                "category_label": "Personal Loans",
                "page": 21,
                "section": "Fees",
                "policy_ref": "PL-POL-21",
            },
        },
        {
            "text": "Duplicate chunk from same page and section.",
            "score": 0.81,
            "metadata": {
                "source": "sample_5.pdf",
                "category_label": "Personal Loans",
                "page": 21,
                "section": "Fees",
                "policy_ref": "PL-POL-21",
            },
        },
    ]
    citations = build_citations(chunks)
    assert len(citations) == 1
    assert citations[0]["document"] == "sample_5.pdf"
    assert citations[0]["page"] == 21


def test_rewrite_follow_up_query():
    history = [
        {"role": "user", "content": "What is the 1-year fixed deposit interest rate?"},
        {"role": "assistant", "content": "The regular rate is 7.50% p.a."},
    ]
    rewritten = rewrite_follow_up_query("What about senior citizens?", history)
    assert "fixed deposit" in rewritten.lower()
    assert "senior citizens" in rewritten.lower()


def test_numpy_vector_store_save_load_filter_and_delete(tmp_path):
    from app.services.vector_store import VectorStore

    store = VectorStore(persist_dir=tmp_path)
    chunks = [
        {
            "id": "c1",
            "text": "Personal loan foreclosure charge is 3%.",
            "metadata": {"source": "sample_5.pdf", "category": "personal_loans", "file_hash": "h1"},
        },
        {
            "id": "c2",
            "text": "Minimum FD deposit is ₹1,000.",
            "metadata": {"source": "sample_1.pdf", "category": "fixed_deposits_wealth", "file_hash": "h2"},
        },
    ]
    embeddings = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]
    store.add_chunks(chunks, embeddings)

    reloaded = VectorStore(persist_dir=tmp_path)
    assert reloaded.count() == 2
    assert reloaded.get_indexed_hash("sample_5.pdf") == "h1"

    hits = reloaded.search([0.9, 0.1, 0.0], top_k=2, category_filter="personal_loans")
    assert len(hits) == 1
    assert hits[0]["id"] == "c1"
    assert hits[0]["score"] > 0.9

    reloaded.delete_document("sample_5.pdf")
    assert reloaded.count() == 1
    assert reloaded.get_indexed_hash("sample_5.pdf") is None
