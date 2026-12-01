"""Tests for undefined_terms check."""

from backend.models import Contract, Section, TermUse, DefinedTerm
from backend.checks import undefined_terms


def test_undefined_terms_positive():
    """Test finding undefined terms."""
    contract = Contract(
        raw_text='This is a test agreement. "Party A" means the first party. Party A agrees to terms. Third Party shall comply.',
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
        ],
        term_uses=[
            TermUse(
                term="Party A",
                section_id="2",
                quote="Party A agrees to terms.",
            ),
            TermUse(
                term="Third Party",
                section_id="2",
                quote="Third Party shall comply.",
            ),
        ],
        references=[],
        obligations=[],
    )

    findings = undefined_terms(contract)

    assert len(findings) == 1
    assert findings[0].check_name == "undefined_terms"
    assert findings[0].severity == "medium"
    assert "Third Party" in findings[0].explanation
    assert findings[0].section_ids == ["2"]


def test_undefined_terms_negative():
    """Test no finding when all terms are defined."""
    contract = Contract(
        raw_text='This is a test agreement. "Party A" means the first party. "Party B" means the second party. Party A agrees to terms. Party B shall comply.',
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

    findings = undefined_terms(contract)

    assert len(findings) == 0


def test_undefined_terms_plural_match():
    """Test plural/singular matching (e.g., 'Parties' matches 'Party')."""
    contract = Contract(
        raw_text='This is a test agreement. "Party" means a party to this agreement. The Parties shall perform their obligations.',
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

    findings = undefined_terms(contract)

    assert len(findings) == 0  # "Parties" should match "Party"


def test_undefined_terms_stoplist():
    """Test that stoplist terms are ignored."""
    contract = Contract(
        raw_text="This is a test agreement. This Agreement is entered into. See Section 1 for details. The Effective Date is January 1, 2024.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
        ],
        defined_terms=[],
        term_uses=[
            TermUse(
                term="Agreement",
                section_id="1",
                quote="This Agreement is entered into.",
            ),
            TermUse(
                term="Section",
                section_id="1",
                quote="See Section 1 for details.",
            ),
        ],
        references=[],
        obligations=[],
    )

    findings = undefined_terms(contract)

    assert len(findings) == 0  # All stoplist terms should be ignored


def test_undefined_terms_multiple_sections():
    """Test undefined term used in multiple sections (limit to 3)."""
    contract = Contract(
        raw_text="Test. UndefinedTerm used. UndefinedTerm used. UndefinedTerm used. UndefinedTerm used. UndefinedTerm used.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Section 2", start=101, end=200),
            Section(id="3", title=None, text="Section 3", start=201, end=300),
            Section(id="4", title=None, text="Section 4", start=301, end=400),
            Section(id="5", title=None, text="Section 5", start=401, end=500),
        ],
        defined_terms=[],
        term_uses=[
            TermUse(term="UndefinedTerm", section_id="2", quote="UndefinedTerm used"),
            TermUse(term="UndefinedTerm", section_id="3", quote="UndefinedTerm used"),
            TermUse(term="UndefinedTerm", section_id="4", quote="UndefinedTerm used"),
            TermUse(term="UndefinedTerm", section_id="5", quote="UndefinedTerm used"),  # 4th section
        ],
        references=[],
        obligations=[],
    )

    findings = undefined_terms(contract)

    assert len(findings) == 1
    assert len(findings[0].section_ids) <= 3  # Limited to 3 sections


def test_undefined_terms_deterministic():
    """Test that output is deterministic."""
    contract = Contract(
        raw_text="Test. UndefinedTerm used.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Section 2", start=101, end=200),
        ],
        defined_terms=[],
        term_uses=[
            TermUse(term="UndefinedTerm", section_id="2", quote="UndefinedTerm used"),
        ],
        references=[],
        obligations=[],
    )

    findings1 = undefined_terms(contract)
    findings2 = undefined_terms(contract)

    assert len(findings1) == len(findings2)
    assert findings1[0].id == findings2[0].id

def test_undefined_effective_date_is_flagged():
    """Effective Date is not on the stoplist: using it without defining it is a finding."""
    contract = Contract(
        raw_text="The Effective Date is January 1, 2024.",
        sections=[Section(id="1", title=None, text="Terms", start=0, end=40)],
        defined_terms=[],
        term_uses=[TermUse(term="Effective Date", section_id="1", quote="The Effective Date is January 1, 2024.")],
        references=[],
        obligations=[],
    )
    findings = undefined_terms(contract)
    assert len(findings) == 1
    assert "Effective Date" in findings[0].explanation
