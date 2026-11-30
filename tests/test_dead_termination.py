"""Tests for dead_termination check."""

from backend.models import Contract, Section, Obligation, ObligationKind, Unit
from backend.checks import dead_termination


def test_dead_termination_positive():
    """Test finding when notice period exceeds term length."""
    contract = Contract(
        raw_text="Test agreement. Initial term is 60 days. Either party may terminate with 90 days notice.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Term", start=101, end=200),
            Section(id="3", title=None, text="Termination", start=201, end=300),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.TERM_LENGTH,
                subject="initial_term",
                party="both",
                value=60.0,
                unit=Unit.DAYS,
                section_id="2",
                quote="Initial term is 60 days.",
            ),
            Obligation(
                kind=ObligationKind.NOTICE_PERIOD,
                subject="termination_notice",
                party="either_party",
                value=90.0,
                unit=Unit.DAYS,
                section_id="3",
                quote="Either party may terminate with 90 days notice.",
            ),
        ],
    )

    findings = dead_termination(contract)

    assert len(findings) == 1
    assert findings[0].check_name == "dead_termination"
    assert findings[0].severity == "high"
    assert "90.0 days" in findings[0].explanation
    assert "60.0 days" in findings[0].explanation


def test_dead_termination_negative():
    """Test no finding when notice period is within term length."""
    contract = Contract(
        raw_text="Test agreement. Initial term is 1 year (365 days). Either party may terminate with 30 days notice.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Term", start=101, end=200),
            Section(id="3", title=None, text="Termination", start=201, end=300),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.TERM_LENGTH,
                subject="initial_term",
                party="both",
                value=1.0,
                unit=Unit.YEARS,
                section_id="2",
                quote="Initial term is 1 year (365 days).",
            ),
            Obligation(
                kind=ObligationKind.NOTICE_PERIOD,
                subject="termination_notice",
                party="either_party",
                value=30.0,
                unit=Unit.DAYS,
                section_id="3",
                quote="Either party may terminate with 30 days notice.",
            ),
        ],
    )

    findings = dead_termination(contract)

    assert len(findings) == 0  # 30 days < 365 days, OK


def test_dead_termination_same_duration():
    """Test no finding when notice period equals term length."""
    contract = Contract(
        raw_text="Test agreement. Initial term is 365 days. Either party may terminate with 365 days notice.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Term", start=101, end=200),
            Section(id="3", title=None, text="Termination", start=201, end=300),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.TERM_LENGTH,
                subject="initial_term",
                party="both",
                value=365.0,
                unit=Unit.DAYS,
                section_id="2",
                quote="Initial term is 365 days.",
            ),
            Obligation(
                kind=ObligationKind.NOTICE_PERIOD,
                subject="termination_notice",
                party="either_party",
                value=365.0,
                unit=Unit.DAYS,
                section_id="3",
                quote="Either party may terminate with 365 days notice.",
            ),
        ],
    )

    findings = dead_termination(contract)

    assert len(findings) == 0  # Equal durations, not >


def test_dead_termination_missing_term():
    """Test no finding when term length is missing."""
    contract = Contract(
        raw_text="Test agreement. Either party may terminate with 90 days notice.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="3", title=None, text="Termination", start=201, end=300),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.NOTICE_PERIOD,
                subject="termination_notice",
                party="either_party",
                value=90.0,
                unit=Unit.DAYS,
                section_id="3",
                quote="Either party may terminate with 90 days notice.",
            ),
        ],
    )

    findings = dead_termination(contract)

    assert len(findings) == 0  # No term length to compare


def test_dead_termination_missing_notice():
    """Test no finding when notice period is missing."""
    contract = Contract(
        raw_text="Test agreement. Initial term is 1 year.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Term", start=101, end=200),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.TERM_LENGTH,
                subject="initial_term",
                party="both",
                value=1.0,
                unit=Unit.YEARS,
                section_id="2",
                quote="Initial term is 1 year.",
            ),
        ],
    )

    findings = dead_termination(contract)

    assert len(findings) == 0  # No notice period to compare


def test_dead_termination_non_termination_notice():
    """Test no finding for non-termination notice periods."""
    contract = Contract(
        raw_text="Test agreement. Initial term is 1 year (365 days). Contract renewal notice is 90 days.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Term", start=101, end=200),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.TERM_LENGTH,
                subject="initial_term",
                party="both",
                value=1.0,
                unit=Unit.YEARS,
                section_id="2",
                quote="Initial term is 1 year (365 days).",
            ),
            Obligation(
                kind=ObligationKind.NOTICE_PERIOD,
                subject="contract_renewal_notice",
                party="both",
                value=90.0,
                unit=Unit.DAYS,
                section_id="2",
                quote="Contract renewal notice is 90 days.",
            ),
        ],
    )

    findings = dead_termination(contract)

    assert len(findings) == 0  # Not a termination notice


def test_dead_termination_deterministic():
    """Test that output is deterministic."""
    contract = Contract(
        raw_text="Test. Initial term is 60 days. Termination notice is 90 days.",
        sections=[
            Section(id="1", title=None, text="Definitions", start=0, end=100),
            Section(id="2", title=None, text="Term", start=101, end=200),
            Section(id="3", title=None, text="Termination", start=201, end=300),
        ],
        defined_terms=[],
        term_uses=[],
        references=[],
        obligations=[
            Obligation(
                kind=ObligationKind.TERM_LENGTH,
                subject="initial_term",
                party="both",
                value=60.0,
                unit=Unit.DAYS,
                section_id="2",
                quote="Initial term is 60 days.",
            ),
            Obligation(
                kind=ObligationKind.NOTICE_PERIOD,
                subject="termination_notice",
                party="either_party",
                value=90.0,
                unit=Unit.DAYS,
                section_id="3",
                quote="Termination notice is 90 days.",
            ),
        ],
    )

    findings1 = dead_termination(contract)
    findings2 = dead_termination(contract)

    assert len(findings1) == len(findings2)
    assert findings1[0].id == findings2[0].id