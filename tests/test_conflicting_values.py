"""Tests for conflicting_values check."""

from backend.models import Contract, Section, Obligation, ObligationKind, Unit
from backend.checks import conflicting_values


def test_conflicting_values_positive_payment():
    """Test finding conflicting payment values."""
    contract = Contract(
        raw_text="Test agreement. Invoice payment is due in 30 days. Invoice payment is due in 15 days.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Payment Terms", start=101, end=200),
            Section(id="3", title=None, text="Additional Terms", start=201, end=300),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.PAYMENT_DUE,
                subject="invoice_payment",
                party="Party A",
                value=30.0,
                unit=Unit.DAYS,
                section_id="2",
                quote="Invoice payment is due in 30 days.",
            ),
            Obligation(
                kind=ObligationKind.PAYMENT_DUE,
                subject="invoice_payment",
                party="Party A",
                value=15.0,
                unit=Unit.DAYS,
                section_id="3",
                quote="Invoice payment is due in 15 days.",
            ),
        ],
    )

    findings = conflicting_values(contract)

    assert len(findings) == 1
    assert findings[0].check_name == "conflicting_values"
    assert findings[0].severity == "high"  # payment_due is high severity
    assert "invoice_payment" in findings[0].explanation
    assert len(findings[0].section_ids) == 2


def test_conflicting_values_positive_term_length():
    """Test finding conflicting term length values."""
    contract = Contract(
        raw_text="Test agreement. Initial term is 2 years. Initial term is 365 days.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Term", start=101, end=200),
            Section(id="3", title=None, text="Extensions", start=201, end=300),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.TERM_LENGTH,
                subject="initial_term",
                party="both",
                value=2.0,
                unit=Unit.YEARS,
                section_id="2",
                quote="Initial term is 2 years.",
            ),
            Obligation(
                kind=ObligationKind.TERM_LENGTH,
                subject="initial_term",
                party="both",
                value=365.0,
                unit=Unit.DAYS,
                section_id="3",
                quote="Initial term is 365 days.",
            ),
        ],
    )

    findings = conflicting_values(contract)

    assert len(findings) == 1
    assert findings[0].severity == "high"  # term_length is high severity


def test_conflicting_values_negative_same_subject():
    """Test no conflict when subject differs (even if kind matches)."""
    contract = Contract(
        raw_text="Test agreement. Deposit of $1000 required. Final payment is $5000.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Terms", start=101, end=200),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.PAYMENT_DUE,
                subject="deposit",
                party="Party A",
                value=1000.0,
                unit=Unit.CURRENCY,
                section_id="2",
                quote="Deposit of $1000 required.",
            ),
            Obligation(
                kind=ObligationKind.PAYMENT_DUE,
                subject="final_payment",
                party="Party A",
                value=5000.0,
                unit=Unit.CURRENCY,
                section_id="2",
                quote="Final payment is $5000.",
            ),
        ],
    )

    findings = conflicting_values(contract)

    assert len(findings) == 0  # Different subjects, no conflict


def test_conflicting_values_negative_same_value():
    """Test no conflict when values are the same."""
    contract = Contract(
        raw_text="Test agreement. Termination notice is 30 days.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Terms", start=101, end=200),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.NOTICE_PERIOD,
                subject="termination_notice",
                party="either_party",
                value=30.0,
                unit=Unit.DAYS,
                section_id="2",
                quote="Termination notice is 30 days.",
            ),
            Obligation(
                kind=ObligationKind.NOTICE_PERIOD,
                subject="termination_notice",
                party="either_party",
                value=30.0,
                unit=Unit.DAYS,
                section_id="2",
                quote="Termination notice is 30 days.",
            ),
        ],
    )

    findings = conflicting_values(contract)

    assert len(findings) == 0  # Same values, no conflict


def test_conflicting_values_medium_severity():
    """Test medium severity for non-payment/term obligations."""
    contract = Contract(
        raw_text="Test agreement. Termination notice is 30 days. Termination notice is 60 days.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Terms", start=101, end=200),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.NOTICE_PERIOD,
                subject="termination_notice",
                party="either_party",
                value=30.0,
                unit=Unit.DAYS,
                section_id="2",
                quote="Termination notice is 30 days.",
            ),
            Obligation(
                kind=ObligationKind.NOTICE_PERIOD,
                subject="termination_notice",
                party="either_party",
                value=60.0,
                unit=Unit.DAYS,
                section_id="2",
                quote="Termination notice is 60 days.",
            ),
        ],
    )

    findings = conflicting_values(contract)

    assert len(findings) == 1
    assert findings[0].severity == "medium"  # NOT high severity


def test_conflicting_values_time_unit_normalization():
    """Test that time units are normalized for comparison."""
    contract = Contract(
        raw_text="Test agreement. Termination notice is 2 weeks. Termination notice is 14 days.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Terms", start=101, end=200),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.NOTICE_PERIOD,
                subject="termination_notice",
                party="either_party",
                value=2.0,
                unit=Unit.WEEKS,
                section_id="2",
                quote="Termination notice is 2 weeks.",
            ),
            Obligation(
                kind=ObligationKind.NOTICE_PERIOD,
                subject="termination_notice",
                party="either_party",
                value=14.0,
                unit=Unit.DAYS,
                section_id="2",
                quote="Termination notice is 14 days.",
            ),
        ],
    )

    findings = conflicting_values(contract)

    assert len(findings) == 0  # 2 weeks == 14 days, same normalized value


def test_conflicting_values_deterministic():
    """Test that output is deterministic."""
    contract = Contract(
        raw_text="Test. Pay 10. Pay 20.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Terms", start=101, end=200),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.PAYMENT_DUE,
                subject="test",
                party="Party A",
                value=10.0,
                unit=Unit.CURRENCY,
                section_id="2",
                quote="Pay 10.",
            ),
            Obligation(
                kind=ObligationKind.PAYMENT_DUE,
                subject="test",
                party="Party A",
                value=20.0,
                unit=Unit.CURRENCY,
                section_id="2",
                quote="Pay 20.",
            ),
        ],
    )

    findings1 = conflicting_values(contract)
    findings2 = conflicting_values(contract)

    assert len(findings1) == len(findings2)
    assert findings1[0].id == findings2[0].id