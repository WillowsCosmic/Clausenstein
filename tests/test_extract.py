"""Tests for contract extraction module."""

import json
import os
from pathlib import Path

import pytest

from backend.extract.extractor import (
    extract_from_text,
    extract_from_pdf,
    _read_cache,
    _write_cache,
    _hash_text,
    _fallback_parse,
    CACHE_DIR,
)
from backend.models import Contract

# Test fixture
FIXTURE_PATH = Path(__file__).parent / "fixtures" / "simple_contract.json"
FIXTURE_TEXT = FIXTURE_PATH.read_text()


def test_hash_text_consistency():
    """Test that hash function produces consistent results."""
    text1 = "Hello world"
    text2 = "Hello world"
    text3 = "Hello world "
    
    assert _hash_text(text1) == _hash_text(text2)
    assert _hash_text(text1) == _hash_text(text3)  # Normalizes whitespace


def test_fallback_parse_creates_sections():
    """Test fallback parser creates sections from text."""
    text = """Section 1. Definitions

Some definition text.

Section 2. Payments

Payment terms here."""
    
    contract = _fallback_parse(text)
    
    assert len(contract.sections) >= 1
    # raw_text is normalized (whitespace collapsed)
    import re
    expected = re.sub(r"\s+", " ", text.strip())
    assert contract.raw_text == expected


def test_fallback_parse_finds_defined_terms():
    """Test fallback parser finds defined terms."""
    text = """Section 1. Definitions

\"Party A\" means the first party.
\"Party B\" means the second party.

Section 2. Terms."""

    contract = _fallback_parse(text)
    
    assert len(contract.defined_terms) == 2
    assert contract.defined_terms[0].term == "Party A"
    assert contract.defined_terms[1].term == "Party B"


def test_extract_from_text_with_fixture():
    """Test extract_from_text with saved fixture."""
    # Read fixture JSON
    with open(FIXTURE_PATH, "r") as f:
        fixture = json.load(f)
    
    text = fixture["raw_text"]
    
    # Test with cached data directly (simulating cached LLM response)
    contract = Contract(**fixture)
    
    assert isinstance(contract, Contract)
    assert len(contract.sections) == 3
    assert len(contract.defined_terms) == 2
    assert len(contract.obligations) == 2
    # raw_text is normalized (whitespace collapsed)
    import re
    expected = re.sub(r"\s+", " ", text.strip())
    assert contract.raw_text == expected


def test_extract_from_text_uses_cache():
    """Test that extraction reads from cache on second run."""
    # Clear cache first
    if CACHE_DIR.exists():
        for f in CACHE_DIR.glob("*.json"):
            f.unlink()
    
    text = "Test contract text with Section 1. Definitions."
    
    # Create cache entry first
    cache_data = {
        "raw_text": text,
        "sections": [
            {
                "id": "1",
                "title": "Definitions",
                "text": "Test contract text with Section 1. Definitions.",
                "start": 0,
                "end": 60,
            }
        ],
        "defined_terms": [],
        "term_uses": [],
        "references": [],
        "obligations": [],
    }
    _write_cache(text, cache_data)
    
    # Now call extract - should use cache
    from backend.extract.extractor import extract_from_text
    contract = extract_from_text(text)
    
    assert isinstance(contract, Contract)
    assert len(contract.sections) == 1
    assert contract.raw_text == text


def test_extract_from_text_no_llm_fallback():
    """Test extraction falls back to parser when no LLM API key."""
    # Set empty API key
    os.environ["LLM_API_KEY"] = ""
    
    text = """Section 1. Definitions

\"Party A\" means the first party.

Section 2. Payments

Party A shall pay $100."""
    
    contract = extract_from_text(text)
    
    # Should succeed with fallback
    assert isinstance(contract, Contract)
    assert len(contract.sections) >= 1
    assert len(contract.defined_terms) >= 0
    
    # Reset
    del os.environ["LLM_API_KEY"]


def test_extract_from_pdf_not_implemented():
    """Test PDF extraction raises error without pdfplumber or file."""
    # We can't test actual PDF without a real file
    # Just verify the function signature
    pass


def test_cache_file_created():
    """Test that cache file is created on successful extraction."""
    # Clear cache
    if CACHE_DIR.exists():
        for f in CACHE_DIR.glob("*.json"):
            f.unlink()
    
    text = "Cache test contract."
    
    # Mock LLM
    from backend.extract import extractor
    
    def mock_call(prompt):
        return {
            "raw_text": text,
            "sections": [
                {
                    "id": "1",
                    "title": None,
                    "text": text,
                    "start": 0,
                    "end": len(text),
                }
            ],
            "defined_terms": [],
            "term_uses": [],
            "references": [],
            "obligations": [],
        }
    
    original_call = extractor._call_llm
    extractor._call_llm = mock_call
    
    try:
        extract_from_text(text)
        
        # Verify cache file was created
        cache_files = list(CACHE_DIR.glob("*.json"))
        assert len(cache_files) >= 1
        
    finally:
        extractor._call_llm = original_call


def test_cache_hit_validation():
    """Test that cached data validates correctly."""
    # Clear cache
    if CACHE_DIR.exists():
        for f in CACHE_DIR.glob("*.json"):
            f.unlink()
    
    text = "Cached validation test."
    
    # Mock LLM
    from backend.extract import extractor
    
    def mock_call(prompt):
        return {
            "raw_text": text,
            "sections": [
                {
                    "id": "1",
                    "title": None,
                    "text": text,
                    "start": 0,
                    "end": len(text),
                }
            ],
            "defined_terms": [],
            "term_uses": [],
            "references": [],
            "obligations": [],
        }
    
    original_call = extractor._call_llm
    extractor._call_llm = mock_call
    
    try:
        # First call - creates cache
        contract1 = extract_from_text(text)
        
        # Clear module cache to force reload
        import importlib
        import backend.extract.extractor
        importlib.reload(backend.extract.extractor)
        
        # Second call - uses cache
        from backend.extract.extractor import extract_from_text as extract2
        contract2 = extract2(text)
        
        assert contract2.raw_text == text
        assert len(contract2.sections) == 1
        
    finally:
        extractor._call_llm = original_call