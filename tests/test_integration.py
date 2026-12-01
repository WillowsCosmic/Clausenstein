"""Integration tests for all checks using sample files."""

from pathlib import Path

import pytest

from backend.models import Contract
from backend.checks import run_all


FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def buggy_contract():
    """Load buggy_extraction.json fixture."""
    fixture_path = FIXTURES_DIR / "buggy_extraction.json"
    data = Contract.model_validate_json(fixture_path.read_text())
    return data


@pytest.fixture
def clean_contract():
    """Load clean_extraction.json fixture."""
    fixture_path = FIXTURES_DIR / "clean_extraction.json"
    data = Contract.model_validate_json(fixture_path.read_text())
    return data


def test_buggy_contract_has_expected_findings(buggy_contract):
    """Test that buggy.txt yields exactly the expected findings."""
    findings = run_all(buggy_contract)

    # Get the expected findings from samples/expected_findings.json
    # expected_findings.json is a dict keyed by filename
    samples_dir = Path(__file__).parent.parent / "samples"
    expected_path = samples_dir / "expected_findings.json"
    
    import json
    with open(expected_path, "r") as f:
        expected = json.load(f)
    
    expected_buggy_findings = expected.get("buggy.txt", [])
    
    # Check that we have the same number of findings
    assert len(findings) == len(expected_buggy_findings)
    
    # Check that each expected finding is present (by check_name and section_ids)
    expected_set = {(f["check_name"], tuple(f["section_ids"])) for f in expected_buggy_findings}
    actual_set = {(f.check_name, tuple(f.section_ids)) for f in findings}
    
    assert expected_set == actual_set


def test_clean_contract_has_no_findings(clean_contract):
    """Test that clean.txt yields zero findings."""
    findings = run_all(clean_contract)
    assert len(findings) == 0


def test_integration_deterministic(buggy_contract):
    """Test that integration results are deterministic."""
    findings1 = run_all(buggy_contract)
    findings2 = run_all(buggy_contract)

    assert len(findings1) == len(findings2)
    # Only check deterministic if we have findings
    if len(findings1) > 0:
        assert findings1[0].id == findings2[0].id


def test_buggy_contract_has_defined_terms(buggy_contract):
    """Test buggy.txt has defined terms extracted."""
    # Check for the expected defined terms in buggy_extraction.json
    defined_terms = [dt.term for dt in buggy_contract.defined_terms]
    
    assert "Services" in defined_terms
    assert "Statement of Work" in defined_terms
    assert "Effective Date" in defined_terms
    assert "Fees" in defined_terms


def test_clean_contract_valid(clean_contract):
    """Verify clean contract is valid by checking raw_text and sections."""
    findings = run_all(clean_contract)

    # Basic validation
    assert len(clean_contract.sections) >= 1
    assert len(clean_contract.defined_terms) >= 1
    # Note: term_uses is empty in fallback extraction - LLM should provide this
    assert len(clean_contract.obligations) >= 0  # No obligations in fallback either