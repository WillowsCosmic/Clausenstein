"""Tests for contract data models."""

import pytest
from backend.models import (
    Section,
    DefinedTerm,
    TermUse,
    Reference,
    Obligation,
    ObligationKind,
    Unit,
    Finding,
    Contract,
)


# Valid hand-written example
VALID_CONTRACT_TEXT = """Agreement between Party A and Party B.

Section 1. Definitions

"Party A" means the first party.
"Party B" means the second party.

Section 2. Payments

Party A shall pay Party B $100 within 30 days of invoice. This is as referenced in Section 3.

Section 3. Termination

Either party may terminate with 14 days written notice."""


VALID_CONTRACT = Contract(
    raw_text=VALID_CONTRACT_TEXT,
    sections=[
        Section(
            id="1",
            title="Definitions",
            text='Section 1. Definitions\n\n"Party A" means the first party.\n"Party B" means the second party.',
            start=0,
            end=100,
        ),
        Section(
            id="2",
            title="Payments",
            text="Section 2. Payments\n\nParty A shall pay Party B $100 within 30 days of invoice.",
            start=101,
            end=200,
        ),
        Section(
            id="3",
            title="Termination",
            text="Section 3. Termination\n\nEither party may terminate with 14 days written notice.",
            start=201,
            end=300,
        ),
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
            quote="Party A shall pay Party B $100 within 30 days of invoice.",
        )
    ],
    references=[
        Reference(
            from_section="2",
            target_raw="Section 3",
            target_id="3",
            quote="This is as referenced in Section 3.",
        )
    ],
    obligations=[
        Obligation(
            kind=ObligationKind.PAYMENT_DUE,
            subject="invoice_payment",
            party="Party A",
            value=100.0,
            unit=Unit.CURRENCY,
            section_id="2",
            quote="Party A shall pay Party B $100 within 30 days of invoice.",
        ),
        Obligation(
            kind=ObligationKind.NOTICE_PERIOD,
            subject="termination_notice",
            party="either_party",
            value=14.0,
            unit=Unit.DAYS,
            section_id="3",
            quote="Either party may terminate with 14 days written notice.",
        ),
    ],
)


def test_valid_contract_passes():
    """A valid hand-written contract should pass validation."""
    contract = VALID_CONTRACT
    assert contract is not None
    assert len(contract.sections) == 3
    assert len(contract.defined_terms) == 2
    assert len(contract.term_uses) == 1
    assert len(contract.references) == 1
    assert len(contract.obligations) == 2


def test_obligation_days_calculation():
    """Test Obligation.days property for all time units."""
    obligations = [
        Obligation(kind=ObligationKind.PAYMENT_DUE, subject="test", party="Party", value=10.0, unit=Unit.DAYS, section_id="1", quote="quote"),
        Obligation(kind=ObligationKind.NOTICE_PERIOD, subject="test", party="Party", value=2.0, unit=Unit.WEEKS, section_id="1", quote="quote"),
        Obligation(kind=ObligationKind.TERM_LENGTH, subject="test", party="Party", value=3.0, unit=Unit.MONTHS, section_id="1", quote="quote"),
        Obligation(kind=ObligationKind.DEADLINE, subject="test", party="Party", value=1.0, unit=Unit.YEARS, section_id="1", quote="quote"),
        Obligation(kind=ObligationKind.PAYMENT_DUE, subject="test", party="Party", value=5.0, unit=Unit.PERCENT, section_id="1", quote="quote"),
        Obligation(kind=ObligationKind.PAYMENT_DUE, subject="test", party="Party", value=100.0, unit=Unit.CURRENCY, section_id="1", quote="quote"),
    ]
    
    assert obligations[0].days == 10.0  # days
    assert obligations[1].days == 14.0  # 2 weeks * 7
    assert obligations[2].days == 90.0  # 3 months * 30
    assert obligations[3].days == 365.0  # 1 year * 365
    assert obligations[4].days is None  # percent
    assert obligations[5].days is None  # currency


# ============= INVALID CONTRACT TESTS =============


def test_invalid_quote_fails():
    """Contract with a fake quote (not in raw_text) should fail validation."""
    # Use a quote that doesn't exist in the raw_text
    with pytest.raises(ValueError) as exc_info:
        Contract(
            raw_text=VALID_CONTRACT_TEXT,
            sections=[
                Section(
                    id="1",
                    title="Definitions",
                    text="Section 1. Definitions",
                    start=0,
                    end=100,
                )
            ],
            defined_terms=[
                DefinedTerm(
                    term="Party A",
                    definition="the first party",
                    section_id="1",
                    quote="This quote does not exist in the contract",
                )
            ],
            term_uses=[],
            references=[],
            obligations=[],
        )
    
    assert "quote not found in raw_text" in str(exc_info.value)


def test_invalid_section_id_fails():
    """Contract with an unknown section_id should fail validation."""
    with pytest.raises(ValueError) as exc_info:
        Contract(
            raw_text="Some text with a defined term.",
            sections=[
                Section(
                    id="1",
                    title="Definitions",
                    text="Some text with a defined term.",
                    start=0,
                    end=100,
                )
            ],
            defined_terms=[
                DefinedTerm(
                    term="Term",
                    definition="a defined term",
                    section_id="999",  # Non-existent section
                    quote="a defined term",
                )
            ],
            term_uses=[],
            references=[],
            obligations=[],
        )
    
    assert "references unknown section_id" in str(exc_info.value)


def test_duplicate_section_id_fails():
    """Contract with duplicate section IDs should fail validation."""
    with pytest.raises(ValueError) as exc_info:
        Contract(
            raw_text=VALID_CONTRACT_TEXT,
            sections=[
                Section(
                    id="1",
                    title="Definitions",
                    text="Section 1. Definitions",
                    start=0,
                    end=100,
                ),
                Section(
                    id="1",  # Duplicate!
                    title="Payments",
                    text="Section 2. Payments",
                    start=101,
                    end=200,
                ),
            ],
            defined_terms=[],
            term_uses=[],
            references=[],
            obligations=[],
        )
    
    assert "Duplicate section_id found" in str(exc_info.value)


def test_contract_json_schema_export():
    """Test that JSON schema can be exported."""
    schema = Contract.model_json_schema()
    assert schema is not None
    assert "title" in schema
    assert "properties" in schema
    assert "raw_text" in schema["properties"]