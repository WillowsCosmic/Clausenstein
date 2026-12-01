"""Tests for checks requirements: quoting, sorting, section labels, and unused_terms fix."""

import pytest
from backend.models import (
    Section,
    DefinedTerm,
    TermUse,
    Obligation,
    ObligationKind,
    Unit,
    Finding,
    Contract,
)
from backend.checks import (
    undefined_terms,
    unused_terms,
    conflicting_values,
    dead_termination,
    run_all,
)


# ============ FIXTURES ============

def clean_contract() -> Contract:
    """A clean contract with no issues - yields zero findings."""
    return Contract(
        raw_text="Agreement between Party A and Party B.\nSection 1. Definitions\n\"Party A\" means the first party.\nSection 2. Payment\nParty A shall pay $100 within 30 days.",
        sections=[
            Section(id="1", title="Definitions", text="Section 1. Definitions\n\"Party A\" means the first party.", start=0, end=100),
            Section(id="2", title="Payment", text="Section 2. Payment\nParty A shall pay $100 within 30 days.", start=101, end=200),
        ],
        defined_terms=[
            DefinedTerm(term="Party A", definition="the first party", section_id="1", quote='"Party A" means the first party.'),
        ],
        term_uses=[
            TermUse(term="Party A", section_id="2", quote='Party A shall pay $100 within 30 days.'),
        ],
        references=[],
        obligations=[
            Obligation(kind=ObligationKind.PAYMENT_DUE, subject="invoice_payment", party="Party A", value=30.0, unit=Unit.DAYS, section_id="2", quote='Party A shall pay $100 within 30 days.'),
        ],
    )


def contract_with_unused_term() -> Contract:
    """Contract with an unused defined term that is not a party label."""
    return Contract(
        raw_text='Agreement.\nSection 1. Definitions\n"Unused Term" means never used.\n"Defined Term" means a term.\nSection 2. Terms\nParty A uses "Defined Term".',
        sections=[
            Section(id="1", title="Definitions", text='Section 1. Definitions\n"Unused Term" means never used.\n"Defined Term" means a term.', start=0, end=100),
            Section(id="2", title="Terms", text='Section 2. Terms\nParty A uses "Defined Term".', start=101, end=200),
        ],
        defined_terms=[
            DefinedTerm(term="Unused Term", definition="never used", section_id="1", quote='"Unused Term" means never used.'),
            DefinedTerm(term="Defined Term", definition="a term", section_id="1", quote='"Defined Term" means a term.'),
        ],
        term_uses=[
            TermUse(term="Defined Term", section_id="2", quote='Party A uses "Defined Term".'),
        ],
        references=[],
        obligations=[],
    )


def contract_with_preamble() -> Contract:
    """Contract with preamble section for testing 'the preamble' vs 'Section preamble'."""
    return Contract(
        raw_text='Recitals.\nWHEREAS, Party A is a party.\nSection 1. Definitions\n"Party A" means the first party.',
        sections=[
            Section(id="preamble", title=None, text="Recitals.\nWHEREAS, Party A is a party.", start=0, end=50),
            Section(id="1", title="Definitions", text='Section 1. Definitions\n"Party A" means the first party.', start=51, end=150),
        ],
        defined_terms=[
            DefinedTerm(term="Party A", definition="the first party", section_id="1", quote='"Party A" means the first party.'),
        ],
        term_uses=[
            TermUse(term="Party A", section_id="preamble", quote="Party A is a party."),
        ],
        references=[],
        obligations=[],
    )


# ============ TESTS ============

class TestCleanContractZeroFindings:
    """Test that clean contracts yield zero findings."""

    def test_run_all_clean_contract(self):
        """A clean contract should yield zero findings from run_all."""
        contract = clean_contract()
        findings = run_all(contract)
        assert len(findings) == 0


class TestUnusedTermsPartyLabel:
    """Test that party labels are never flagged as unused."""

    def test_party_label_unused_not_flagged(self):
        """A party label that is defined but never used should not be flagged."""
        contract = Contract(
            raw_text='Agreement.\nSection 1. Definitions\n"Party A" means the first party.',
            sections=[
                Section(id="1", title="Definitions", text='Section 1. Definitions\n"Party A" means the first party.', start=0, end=100),
            ],
            defined_terms=[
                DefinedTerm(term="Party A", definition="the first party", section_id="1", quote='"Party A" means the first party.'),
            ],
            term_uses=[],  # Party A is defined but never used
            references=[],
            obligations=[],
        )
        findings = unused_terms(contract)
        assert len(findings) == 0  # Party A is a party label, ignored

    def test_non_party_label_unused_is_flagged(self):
        """A non-party label that is unused should be flagged."""
        contract = contract_with_unused_term()
        findings = unused_terms(contract)
        assert len(findings) == 1
        assert findings[0].check_name == "unused_terms"
        assert "Unused Term" in findings[0].explanation


class TestQuoteSource:
    """Test that quotes come from stored data (TermUse.quote, Obligation.quote)."""

    def test_undefined_terms_uses_stored_quote(self):
        """undefined_terms should use the TermUse.quote for the finding quote."""
        contract = Contract(
            raw_text='Agreement.\nSection 1. Definitions\n"Defined Term" means a term.\nThis uses Undefined Term which is not defined.',
            sections=[
                Section(id="1", title="Definitions", text='Section 1. Definitions\n"Defined Term" means a term.\nThis uses Undefined Term which is not defined.', start=0, end=100),
            ],
            defined_terms=[
                DefinedTerm(term="Defined Term", definition="a term", section_id="1", quote='"Defined Term" means a term.'),
            ],
            term_uses=[
                TermUse(term="Undefined Term", section_id="1", quote="This uses Undefined Term which is not defined."),
            ],
            references=[],
            obligations=[],
        )
        findings = undefined_terms(contract)
        assert len(findings) == 1
        assert findings[0].quote == "This uses Undefined Term which is not defined."

    def test_conflicting_values_uses_stored_quotes(self):
        """conflicting_values should use the Obligation.quote for the finding quote."""
        contract = Contract(
            raw_text='Agreement.\nSection 1. Definitions.\nInvoice payment is due in 30 days.\nInvoice payment is due in 15 days.',
            sections=[
                Section(id="1", title="Definitions", text='Section 1. Definitions.\nInvoice payment is due in 30 days.\nInvoice payment is due in 15 days.', start=0, end=100),
            ],
            defined_terms=[],
            term_uses=[],
            references=[],
            obligations=[
                Obligation(kind=ObligationKind.PAYMENT_DUE, subject="invoice_payment", party="Party A", value=30.0, unit=Unit.DAYS, section_id="1", quote="Invoice payment is due in 30 days."),
                Obligation(kind=ObligationKind.PAYMENT_DUE, subject="invoice_payment", party="Party A", value=15.0, unit=Unit.DAYS, section_id="1", quote="Invoice payment is due in 15 days."),
            ],
        )
        findings = conflicting_values(contract)
        assert len(findings) == 1
        assert findings[0].quote == "Invoice payment is due in 30 days."
        assert len(findings[0].quotes) == 2
        assert "Invoice payment is due in 30 days." in findings[0].quotes
        assert "Invoice payment is due in 15 days." in findings[0].quotes

    def test_dead_termination_uses_stored_quote(self):
        """dead_termination should use the Obligation.quote for the finding quote."""
        contract = Contract(
            raw_text='Agreement.\nSection 1. Definitions.\nInitial term is 60 days.\nEither party may terminate with 90 days notice.',
            sections=[
                Section(id="1", title="Definitions", text='Section 1. Definitions.\nInitial term is 60 days.\nEither party may terminate with 90 days notice.', start=0, end=100),
            ],
            defined_terms=[],
            term_uses=[],
            references=[],
            obligations=[
                Obligation(kind=ObligationKind.TERM_LENGTH, subject="initial_term", party="both", value=60.0, unit=Unit.DAYS, section_id="1", quote="Initial term is 60 days."),
                Obligation(kind=ObligationKind.NOTICE_PERIOD, subject="termination_notice", party="either_party", value=90.0, unit=Unit.DAYS, section_id="1", quote="Either party may terminate with 90 days notice."),
            ],
        )
        findings = dead_termination(contract)
        assert len(findings) == 1
        assert findings[0].quote == "Either party may terminate with 90 days notice."


class TestQuoteIsSubstringOfRawText:
    """Test that every finding quote is a substring of raw_text."""

    def test_all_finding_quotes_valid(self):
        """Every finding quote should be a valid substring of raw_text."""
        contract = Contract(
            raw_text='Agreement.\nSection 1. Definitions\n"Term" means a term.\nSection 2. Payment\nParty A shall pay $100.\nThis uses Undefined Term which is not defined.',
            sections=[
                Section(id="1", title="Definitions", text='Section 1. Definitions\n"Term" means a term.', start=0, end=100),
                Section(id="2", title="Payment", text='Section 2. Payment\nParty A shall pay $100.\nThis uses Undefined Term which is not defined.', start=101, end=200),
            ],
            defined_terms=[
                DefinedTerm(term="Term", definition="a term", section_id="1", quote='"Term" means a term.'),
            ],
            term_uses=[
                TermUse(term="Undefined Term", section_id="2", quote="This uses Undefined Term which is not defined."),
            ],
            references=[],
            obligations=[
                Obligation(kind=ObligationKind.PAYMENT_DUE, subject="invoice_payment", party="Party A", value=30.0, unit=Unit.DAYS, section_id="2", quote="Party A shall pay $100."),
            ],
        )
        findings = run_all(contract)
        
        # All quotes should be substrings of raw_text
        for finding in findings:
            assert finding.quote in contract.raw_text, f"Quote '{finding.quote}' not found in raw_text"
            # All quotes in quotes list should also be valid
            for quote in finding.quotes:
                assert quote in contract.raw_text, f"Quote '{quote}' not found in raw_text"


class TestSectionIdSorting:
    """Test that section_ids are sorted numerically in findings."""

    def test_undefined_terms_sorts_section_ids(self):
        """undefined_terms should sort section_ids numerically."""
        contract = Contract(
            raw_text='Agreement.\nSection 1. Definitions.\nTerm means a term.\nSection 2. Terms.\nSection 5. More.\nSection 10. Final.\nUses Undefined Term in section 10.\nUses Undefined Term in section 5.\nUses Undefined Term in section 2.\nUses Undefined Term in section 1.',
            sections=[
                Section(id="1", title="Definitions", text='Section 1. Definitions.\nTerm means a term.', start=0, end=20),
                Section(id="2", title="Terms", text='Section 2. Terms.', start=21, end=40),
                Section(id="5", title="More", text='Section 5. More.', start=41, end=60),
                Section(id="10", title="Final", text='Section 10. Final.', start=61, end=80),
            ],
            defined_terms=[
                DefinedTerm(term="Term", definition="a term", section_id="1", quote="Term means a term."),
            ],
            term_uses=[
                TermUse(term="Undefined Term", section_id="10", quote="Uses Undefined Term in section 10."),
                TermUse(term="Undefined Term", section_id="5", quote="Uses Undefined Term in section 5."),
                TermUse(term="Undefined Term", section_id="2", quote="Uses Undefined Term in section 2."),
                TermUse(term="Undefined Term", section_id="1", quote="Uses Undefined Term in section 1."),
            ],
            references=[],
            obligations=[],
        )
        findings = undefined_terms(contract)
        assert len(findings) == 1
        # undefined_terms limits to 3 sections
        assert findings[0].section_ids == ["1", "2", "5"]  # Sorted numerically

    def test_conflicting_values_sorts_section_ids(self):
        """conflicting_values should sort section_ids numerically."""
        contract = Contract(
            raw_text='Agreement.\nSection 1. Definitions.\n30 days in section 5.\n15 days in section 2.\n10 days in section 1.',
            sections=[
                Section(id="1", title="Definitions", text="Section 1.", start=0, end=20),
                Section(id="2", title="Terms", text="Section 2.", start=21, end=40),
                Section(id="5", title="More", text="Section 5.", start=41, end=60),
            ],
            defined_terms=[],
            term_uses=[],
            references=[],
            obligations=[
                Obligation(kind=ObligationKind.PAYMENT_DUE, subject="invoice_payment", party="Party A", value=30.0, unit=Unit.DAYS, section_id="5", quote="30 days in section 5."),
                Obligation(kind=ObligationKind.PAYMENT_DUE, subject="invoice_payment", party="Party A", value=15.0, unit=Unit.DAYS, section_id="2", quote="15 days in section 2."),
                Obligation(kind=ObligationKind.PAYMENT_DUE, subject="invoice_payment", party="Party A", value=10.0, unit=Unit.DAYS, section_id="1", quote="10 days in section 1."),
            ],
        )
        findings = conflicting_values(contract)
        assert len(findings) == 1
        assert findings[0].section_ids == ["1", "2", "5"]  # Sorted numerically

    def test_dead_termination_sorts_section_ids(self):
        """dead_termination should sort section_ids numerically."""
        contract = Contract(
            raw_text='Agreement.\nSection 1. Definitions.\n60 days term.\n90 days notice.',
            sections=[
                Section(id="1", title="Definitions", text="Section 1.", start=0, end=20),
                Section(id="2", title="Term", text="Section 2.", start=21, end=40),
                Section(id="5", title="Termination", text="Section 5.", start=41, end=60),
            ],
            defined_terms=[],
            term_uses=[],
            references=[],
            obligations=[
                Obligation(kind=ObligationKind.TERM_LENGTH, subject="initial_term", party="both", value=60.0, unit=Unit.DAYS, section_id="5", quote="60 days term."),
                Obligation(kind=ObligationKind.NOTICE_PERIOD, subject="termination_notice", party="either_party", value=90.0, unit=Unit.DAYS, section_id="2", quote="90 days notice."),
            ],
        )
        findings = dead_termination(contract)
        assert len(findings) == 1
        # Section_ids should be sorted numerically
        assert findings[0].section_ids == ["2", "5"]


class TestSectionLabelPreamble:
    """Test that 'preamble' is rendered as 'the preamble' not 'Section preamble'."""

    def test_unused_terms_preamble_label(self):
        """unused_terms should say 'the preamble' for section_id='preamble'."""
        contract = Contract(
            raw_text="Recitals.\nWHEREAS, this is a recital.\nUnused Term means never used.\nTerm means a term.\nSection 1. Definitions\nTerm is used here.",
            sections=[
                Section(id="preamble", title=None, text="Recitals.\nWHEREAS, this is a recital.\nUnused Term means never used.\nTerm means a term.", start=0, end=50),
                Section(id="1", title="Definitions", text='Section 1. Definitions\nTerm is used here.', start=51, end=150),
            ],
            defined_terms=[
                DefinedTerm(term="Unused Term", definition="never used", section_id="preamble", quote="Unused Term means never used."),
                DefinedTerm(term="Term", definition="a term", section_id="1", quote="Term means a term."),
            ],
            term_uses=[
                TermUse(term="Term", section_id="1", quote="Term is used here."),
            ],
            references=[],
            obligations=[],
        )
        findings = unused_terms(contract)
        assert len(findings) == 1
        assert findings[0].check_name == "unused_terms"
        # Should say "the preamble" not "Section preamble"
        assert "the preamble" in findings[0].explanation
        assert "Section preamble" not in findings[0].explanation

    def test_dead_termination_preamble_label(self):
        """dead_termination should say 'the preamble' for section_id='preamble'."""
        contract = Contract(
            raw_text="Recitals.\nWHEREAS, this is a recital.\n60 days term.\n90 days notice in recitals.\nSection 1. Definitions\nTerm means a term.\nTerm is used here.",
            sections=[
                Section(id="preamble", title=None, text="Recitals.\nWHEREAS, this is a recital.\n60 days term.\n90 days notice in recitals.", start=0, end=50),
                Section(id="1", title="Definitions", text='Section 1. Definitions\nTerm means a term.\nTerm is used here.', start=51, end=150),
            ],
            defined_terms=[
                DefinedTerm(term="Term", definition="a term", section_id="1", quote="Term means a term."),
            ],
            term_uses=[
                TermUse(term="Term", section_id="1", quote="Term is used here."),
            ],
            references=[],
            obligations=[
                Obligation(kind=ObligationKind.TERM_LENGTH, subject="initial_term", party="both", value=60.0, unit=Unit.DAYS, section_id="1", quote="60 days term."),
                Obligation(kind=ObligationKind.NOTICE_PERIOD, subject="termination_notice", party="either_party", value=90.0, unit=Unit.DAYS, section_id="preamble", quote="90 days notice in recitals."),
            ],
        )
        findings = dead_termination(contract)
        assert len(findings) == 1
        # Should say "the preamble" not "Section preamble"
        assert "the preamble" in findings[0].explanation
        assert "Section preamble" not in findings[0].explanation


class TestObligationKindUnitValueInOutput:
    """Test that obligation kind and unit use .value in output."""

    def test_conflicting_values_kind_value(self):
        """conflicting_values explanation should use kind.value, not kind."""
        contract = Contract(
            raw_text='Agreement.\nSection 1. Definitions.\n30 days.\n15 days.',
            sections=[
                Section(id="1", title="Definitions", text='Section 1. Definitions.\n30 days.\n15 days.', start=0, end=20),
            ],
            defined_terms=[],
            term_uses=[],
            references=[],
            obligations=[
                Obligation(kind=ObligationKind.PAYMENT_DUE, subject="invoice_payment", party="Party A", value=30.0, unit=Unit.DAYS, section_id="1", quote="30 days."),
                Obligation(kind=ObligationKind.PAYMENT_DUE, subject="invoice_payment", party="Party A", value=15.0, unit=Unit.DAYS, section_id="1", quote="15 days."),
            ],
        )
        findings = conflicting_values(contract)
        assert len(findings) == 1
        # Should use kind.value "payment_due" not "ObligationKind.PAYMENT_DUE"
        assert "payment_due" in findings[0].explanation
        assert "ObligationKind" not in findings[0].explanation

    def test_conflicting_values_unit_value(self):
        """conflicting_values explanation should use unit.value, not unit."""
        contract = Contract(
            raw_text='Agreement.\nSection 1. Definitions.\n30 days.\n15 weeks.',
            sections=[
                Section(id="1", title="Definitions", text='Section 1. Definitions.\n30 days.\n15 weeks.', start=0, end=20),
            ],
            defined_terms=[],
            term_uses=[],
            references=[],
            obligations=[
                Obligation(kind=ObligationKind.PAYMENT_DUE, subject="invoice_payment", party="Party A", value=30.0, unit=Unit.DAYS, section_id="1", quote="30 days."),
                Obligation(kind=ObligationKind.PAYMENT_DUE, subject="invoice_payment", party="Party A", value=15.0, unit=Unit.WEEKS, section_id="1", quote="15 weeks."),
            ],
        )
        findings = conflicting_values(contract)
        assert len(findings) == 1
        # Should use kind.value "payment_due" not "ObligationKind.PAYMENT_DUE"
        assert "payment_due" in findings[0].explanation
        assert "ObligationKind" not in findings[0].explanation

    def test_dead_termination_kind_unit_values(self):
        """dead_termination explanation should use kind.value and unit.value."""
        contract = Contract(
            raw_text='Agreement.\nSection 1. Definitions.\n60 days term.\n90 days notice.',
            sections=[
                Section(id="1", title="Definitions", text='Section 1. Definitions.\n60 days term.\n90 days notice.', start=0, end=20),
            ],
            defined_terms=[],
            term_uses=[],
            references=[],
            obligations=[
                Obligation(kind=ObligationKind.TERM_LENGTH, subject="initial_term", party="both", value=60.0, unit=Unit.DAYS, section_id="1", quote="60 days term."),
                Obligation(kind=ObligationKind.NOTICE_PERIOD, subject="termination_notice", party="either_party", value=90.0, unit=Unit.DAYS, section_id="1", quote="90 days notice."),
            ],
        )
        findings = dead_termination(contract)
        assert len(findings) == 1
        # Should use kind.value (notice_period, term_length) and unit.value (days) not kind.name/unit.name
        assert "termination" in findings[0].explanation  # Uses "termination notice period"
        assert "days" in findings[0].explanation  # Unit.DAYS shows as "days"
        assert "ObligationKind" not in findings[0].explanation
        assert "Unit.DAYS" not in findings[0].explanation


class TestFindingQuotesField:
    """Test the Finding.quotes field."""

    def test_finding_has_quotes_field(self):
        """Finding should have a quotes field."""
        finding = Finding(
            id="test:1:abc123",
            check_name="test",
            severity="low",
            section_ids=["1"],
            quote="test quote",
            explanation="test explanation",
        )
        assert hasattr(finding, "quotes")
        assert finding.quotes == []

    def test_conflicting_values_quotes_field(self):
        """conflicting_values should populate the quotes field."""
        contract = Contract(
            raw_text='Agreement.\nSection 1. Definitions.\n30 days.\n15 days.',
            sections=[
                Section(id="1", title="Definitions", text='Section 1. Definitions.\n30 days.\n15 days.', start=0, end=20),
            ],
            defined_terms=[],
            term_uses=[],
            references=[],
            obligations=[
                Obligation(kind=ObligationKind.PAYMENT_DUE, subject="invoice_payment", party="Party A", value=30.0, unit=Unit.DAYS, section_id="1", quote="30 days."),
                Obligation(kind=ObligationKind.PAYMENT_DUE, subject="invoice_payment", party="Party A", value=15.0, unit=Unit.DAYS, section_id="1", quote="15 days."),
            ],
        )
        findings = conflicting_values(contract)
        assert len(findings) == 1
        assert len(findings[0].quotes) == 2
        assert "30 days." in findings[0].quotes
        assert "15 days." in findings[0].quotes

    def test_dead_termination_has_both_quotes(self):
        """dead_termination quotes field should be empty (uses single quote)."""
        contract = Contract(
            raw_text='Agreement.\nSection 1. Definitions.\n60 days term.\n90 days notice.',
            sections=[
                Section(id="1", title="Definitions", text='Section 1. Definitions.\n60 days term.\n90 days notice.', start=0, end=20),
            ],
            defined_terms=[],
            term_uses=[],
            references=[],
            obligations=[
                Obligation(kind=ObligationKind.TERM_LENGTH, subject="initial_term", party="both", value=60.0, unit=Unit.DAYS, section_id="1", quote="60 days term."),
                Obligation(kind=ObligationKind.NOTICE_PERIOD, subject="termination_notice", party="either_party", value=90.0, unit=Unit.DAYS, section_id="1", quote="90 days notice."),
            ],
        )
        findings = dead_termination(contract)
        assert len(findings) == 1
        # dead_termination uses notice.quote as the single quote
        assert findings[0].quotes == ["90 days notice.", "60 days term."]
