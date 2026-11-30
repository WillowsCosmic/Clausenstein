"""Tests for FastAPI endpoints."""

import pytest
from fastapi.testclient import TestClient

from backend.api.main import app

client = TestClient(app)


def test_health_endpoint():
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_analyze_endpoint():
    """Test analyze endpoint."""
    response = client.post(
        "/analyze",
        json={
            "text": "Agreement between Party A and Party B.\n\nSection 1. Definitions\n\n\"Party A\" means the first party.",
            "is_pdf": False,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "contract_id" in data
    assert "contract" in data
    assert "findings" in data
    assert data["contract"]["raw_text"] is not None
    assert isinstance(data["findings"], list)


def test_ask_endpoint():
    """Test ask endpoint."""
    response = client.post(
        "/ask",
        json={
            "contract": {
                "raw_text": "Test contract",
                "sections": [{"id": "1", "text": "Test", "start": 0, "end": 10}],
                "defined_terms": [],
                "term_uses": [],
                "references": [],
                "obligations": [],
            },
            "findings": [
                {
                    "id": "test:1:abc",
                    "check_name": "test",
                    "severity": "high",
                    "section_ids": ["1"],
                    "quote": "test",
                    "explanation": "Test finding",
                }
            ],
            "question": "What are the findings?",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert len(data["answer"]) > 0


def test_ask_summary_question():
    """Test ask endpoint with summary question."""
    response = client.post(
        "/ask",
        json={
            "contract": {
                "raw_text": "Test contract",
                "sections": [{"id": "1", "text": "Test", "start": 0, "end": 10}],
                "defined_terms": [],
                "term_uses": [],
                "references": [],
                "obligations": [],
            },
            "findings": [],
            "question": "What is the summary?",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert len(data["answer"]) > 0


def test_ask_undefined_terms_question():
    """Test ask endpoint with undefined terms question."""
    response = client.post(
        "/ask",
        json={
            "contract": {
                "raw_text": "Test contract",
                "sections": [{"id": "1", "text": "Test", "start": 0, "end": 10}],
                "defined_terms": [],
                "term_uses": [],
                "references": [],
                "obligations": [],
            },
            "findings": [
                {
                    "id": "undefined_terms:1:abc",
                    "check_name": "undefined_terms",
                    "severity": "medium",
                    "section_ids": ["1"],
                    "quote": "test",
                    "explanation": "Term 'Undefined' is undefined",
                }
            ],
            "question": "What about undefined terms?",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert "Undefined" in data["answer"] or "undefined" in data["answer"].lower()