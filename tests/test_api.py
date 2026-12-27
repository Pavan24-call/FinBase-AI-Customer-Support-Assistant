"""API tests using FastAPI TestClient with mocked retrieval and LLM calls."""

import sys
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app

client = TestClient(app)


class FakeVectorStore:
    def count(self):
        return 12


def test_home_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    assert "FinBase" in response.json()["message"]


def test_health_endpoint():
    with patch("app.routes.chat.get_vector_store", return_value=FakeVectorStore()):
        response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["indexed_chunks"] == 12


def test_chat_rejects_empty_question():
    response = client.post("/api/chat", json={"question": "   ", "conversation_id": "t1"})
    assert response.status_code == 400


def test_chat_returns_grounded_answer_with_citations():
    fake_chunks = [
        {
            "id": "c1",
            "text": "Foreclosure before 24 months incurs 3% charge plus 18% GST.",
            "score": 0.91,
            "distance": 0.09,
            "metadata": {
                "source": "sample_5.pdf",
                "category": "personal_loans",
                "category_label": "Personal Loans",
                "page": 21,
                "section": "Section 21: Master Schedule of Personal Loan Fees",
                "policy_ref": "PL-POL-21",
            },
        }
    ]

    with (
        patch("app.routes.chat.get_vector_store", return_value=FakeVectorStore()),
        patch("app.routes.chat.retrieve_chunks", return_value=fake_chunks),
        patch(
            "app.routes.chat.generate_grounded_answer",
            return_value={
                "answer": "The foreclosure charge before 24 months is 3% plus 18% GST.",
                "grounded": True,
            },
        ),
    ):
        response = client.post(
            "/api/chat",
            json={"question": "What is the loan foreclosure fee?", "conversation_id": "t2"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["grounded"] is True
    assert "3%" in data["answer"]
    assert data["sources"][0]["document"] == "sample_5.pdf"


def test_chat_abstains_when_no_relevant_chunks():
    with (
        patch("app.routes.chat.get_vector_store", return_value=FakeVectorStore()),
        patch("app.routes.chat.retrieve_chunks", return_value=[]),
    ):
        response = client.post(
            "/api/chat",
            json={"question": "Does FinBase offer a 30-year home loan?", "conversation_id": "t3"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["grounded"] is False
    assert data["sources"] == []
