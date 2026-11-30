"""Tests for unused_terms check."""

from backend.models import Contract, Section, DefinedTerm, TermUse
from backend.checks import unused_terms


def test_unused_terms_positive():
    """Test finding unused defined terms."""
    contract = Contract(
        raw_text='Test agreement. "Party A" means the first party. "Unused Term" means never used. Party A agrees to terms.',
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Terms", start=101, end=200),
        ],
        defined_terms=[
            DefinedTerm(
                term="Party A",
                definition="the first party",
                section_id="1",
                quote='"Party A" means the first party.',
            ),
            DefinedTerm(
                term="Unused Term",
                definition="a term that is never used",
                section_id="1",
                quote='"Unused Term" means never used.',
            ),
        ],
        term_uses=[
            TermUse(
                term="Party A",
                section_id="2",
                quote="Party A agrees to terms.",
            ),
        ],
        references=[],
        obligations=[],
    )

    findings = unused_terms(contract)

    assert len(findings) == 1
    assert findings[0].check_name == "unused_terms"
    assert findings[0].severity == "low"
    assert "Unused Term" in findings[0].explanation


def test_unused_terms_negative():
    """Test no finding when all terms are used."""
    contract = Contract(
        raw_text='Test agreement. "Party A" means the first party. "Party B" means the second party. Party A agrees to terms. Party B shall comply.',
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Terms", start=101, end=200),
        ],
        defined_terms=[
            DefinedTerm(
                term="Party A",
                definition="the first party",
                section_id="1",
                quote='"Party A" means the first party.',
            ),
            DefinedTerm(
                term="Party B",
                definition="the second party",
                section_id="1",
                quote='"Party B" means the second party.',
            ),
        ],
        term_uses=[
            TermUse(
                term="Party A",
                section_id="2",
                quote="Party A agrees to terms.",
            ),
            TermUse(
                term="Party B",
                section_id="2",
                quote="Party B shall comply.",
            ),
        ],
        references=[],
        obligations=[],
    )

    findings = unused_terms(contract)

    assert len(findings) == 0


def test_unused_terms_plural_match():
    """Test plural/singular matching (e.g., 'Parties' matches 'Party')."""
    contract = Contract(
        raw_text='Test agreement. "Party" means a party to this agreement. The Parties shall perform their obligations.',
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Terms", start=101, end=200),
        ],
        defined_terms=[
            DefinedTerm(
                term="Party",
                definition="a party to this agreement",
                section_id="1",
                quote='"Party" means a party to this agreement.',
            ),
        ],
        term_uses=[
            TermUse(
                term="Parties",
                section_id="2",
                quote="The Parties shall perform their obligations.",
            ),
        ],
        references=[],
        obligations=[],
    )

    findings = unused_terms(contract)

    assert len(findings) == 0  # "Parties" should match "Party"


def test_unused_terms_party_label():
    """Test that party labels are ignored (even if unused)."""
    contract = Contract(
        raw_text='Test agreement. "Party A" means the first party.',
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
        ],
        defined_terms=[
            DefinedTerm(
                term="Party A",
                definition="the first party",
                section_id="1",
                quote='"Party A" means the first party.',
            ),
        ],
        term_uses=[],  # Party A is defined but never used
        references=[],
        obligations=[],
    )

    findings = unused_terms(contract)

    assert len(findings) == 0  # Party A is a party label, ignored


def test_unused_terms_deterministic():
    """Test that output is deterministic."""
    contract = Contract(
        raw_text='Test. "Unused Term" means never used. "Another Term" means something else.',
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
        ],
        defined_terms=[
            DefinedTerm(
                term="Unused Term",
                definition="a term that is never used",
                section_id="1",
                quote='"Unused Term" means never used.',
            ),
            DefinedTerm(
                term="Another Term",
                definition="another term that is never used",
                section_id="1",
                quote='"Another Term" means something else.',
            ),
        ],
        term_uses=[],
        references=[],
        obligations=[],
    )

    findings1 = unused_terms(contract)
    findings2 = unused_terms(contract)

    assert len(findings1) == len(findings2)
    assert len(findings1) >= 1  # At least one unused term
    assert findings1[0].id == findings2[0].id