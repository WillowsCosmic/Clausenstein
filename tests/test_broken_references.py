"""Tests for broken_references check."""

from backend.models import Contract, Section, Reference
from backend.checks import broken_references


def test_broken_references_positive():
    """Test finding broken references."""
    contract = Contract(
        raw_text="Test agreement. Refer to Section 3 for details. See Section 99.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Terms", start=101, end=200),
        ],
        defined_terms=[],
        term_uses=[],
        references=[
            Reference(
                from_section="2",
                target_raw="Section 3",
                target_id="3",
                quote="Refer to Section 3 for details.",
            ),
            Reference(
                from_section="1",
                target_raw="Section 99",
                target_id="99",
                quote="See Section 99.",
            ),
        ],
        obligations=[],
    )

    findings = broken_references(contract)

    assert len(findings) == 2
    assert findings[0].check_name == "broken_references"
    assert findings[0].severity == "high"
    assert "Section 3" in findings[0].explanation
    assert findings[0].section_ids == ["2"]


def test_broken_references_negative():
    """Test no finding when all references are valid."""
    contract = Contract(
        raw_text="Test agreement. See Section 2 for terms. See Section 3 for termination.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Terms", start=101, end=200),
            Section(id="3", title=None, text="Termination", start=201, end=300),
        ],
        defined_terms=[],
        term_uses=[],
        references=[
            Reference(
                from_section="1",
                target_raw="Section 2",
                target_id="2",
                quote="See Section 2 for terms.",
            ),
            Reference(
                from_section="2",
                target_raw="Section 3",
                target_id="3",
                quote="See Section 3 for termination.",
            ),
        ],
        obligations=[],
    )

    findings = broken_references(contract)

    assert len(findings) == 0


def test_broken_references_subsection_allowed():
    """Test that subsection references to existing parent sections are allowed."""
    contract = Contract(
        raw_text="Test agreement. See Section 4.2(b) for details.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="4.2", title=None, text="Payment", start=101, end=200),
        ],
        defined_terms=[],
        term_uses=[],
        references=[
            Reference(
                from_section="1",
                target_raw="Section 4.2(b)",
                target_id="4.2(b)",
                quote="See Section 4.2(b) for details.",
            ),
        ],
        obligations=[],
    )

    findings = broken_references(contract)

    assert len(findings) == 0  # "4.2(b)" is allowed because "4.2" exists


def test_broken_references_subsection_no_parent():
    """Test that subsection references to non-existent parents are flagged."""
    contract = Contract(
        raw_text="Test agreement. See Section 5 for details.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="4", title=None, text="General", start=101, end=200),
        ],
        defined_terms=[],
        term_uses=[],
        references=[
            Reference(
                from_section="1",
                target_raw="Section 5",
                target_id="5",
                quote="See Section 5 for details.",
            ),
        ],
        obligations=[],
    )

    findings = broken_references(contract)

    assert len(findings) == 1
    assert "Section 5" in findings[0].explanation


def test_broken_references_deterministic():
    """Test that output is deterministic."""
    contract = Contract(
        raw_text="Test. See Section 99.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
        ],
        defined_terms=[],
        term_uses=[],
        references=[
            Reference(
                from_section="1",
                target_raw="Section 99",
                target_id="99",
                quote="See Section 99.",
            ),
        ],
        obligations=[],
    )

    findings1 = broken_references(contract)
    findings2 = broken_references(contract)

    assert len(findings1) == len(findings2)
    assert findings1[0].id == findings2[0].id