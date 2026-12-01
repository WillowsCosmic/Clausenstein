"""Tests for FastAPI endpoints."""

import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from unittest.mock import patch

from backend.api.main import app
from backend.models import Contract

client = TestClient(app)


def test_health_endpoint():
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_analyze_endpoint():
    """Test analyze endpoint with patched extraction."""
    # Load buggy_extraction.json fixture
    fixtures_dir = Path(__file__).parent / "fixtures"
    fixture_path = fixtures_dir / "buggy_extraction.json"
    buggy_contract = Contract.model_validate_json(fixture_path.read_text())
    
    # Mock extract_from_text to return the fixture
    with patch("backend.api.main.extract_from_text") as mock_extract:
        mock_extract.return_value = buggy_contract
        
        response = client.post(
            "/analyze",
            json={
                "text": "Test contract text",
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
    # Should have exactly 4 findings from the buggy fixture
    assert len(data["findings"]) == 4


def test_analyze_endpoint_extraction_failure():
    """Test analyze endpoint when extraction fails."""
    # Mock extract_from_text to raise an error
    with patch("backend.api.main.extract_from_text") as mock_extract:
        mock_extract.side_effect = RuntimeError("extraction failed")
        
        response = client.post(
            "/analyze",
            json={
                "text": "Test contract text",
                "is_pdf": False,
            },
        )
    
    assert response.status_code == 500
    data = response.json()
    assert "extraction failed" in data["detail"]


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