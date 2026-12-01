"""Contract data models with validation for traceability and integrity."""

from enum import Enum
from typing import Annotated
import hashlib
import re

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
    field_validator,
)


class ObligationKind(str, Enum):
    PAYMENT_DUE = "payment_due"
    NOTICE_PERIOD = "notice_period"
    TERM_LENGTH = "term_length"
    DEADLINE = "deadline"


class Unit(str, Enum):
    DAYS = "days"
    WEEKS = "weeks"
    MONTHS = "months"
    YEARS = "years"
    PERCENT = "percent"
    CURRENCY = "currency"


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(description="Contract's own numbering, e.g. '4', '4.2', '4.2(b)'")
    title: str | None = Field(default=None, description="Optional section title")
    text: str = Field(description="Full section text")
    start: int = Field(description="Character offset into original document")
    end: int = Field(description="Character offset into original document")

    @field_validator("text")
    @classmethod
    def normalize_whitespace(cls, v: str) -> str:
        return re.sub(r"\s+", " ", v.strip())


class DefinedTerm(BaseModel):
    model_config = ConfigDict(extra="forbid")

    term: str = Field(description="The defined term (capitalized)")
    definition: str = Field(description="The full definition text")
    section_id: str = Field(description="Section where the term is defined")
    quote: str = Field(description="Exact quote from contract text")


class TermUse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    term: str = Field(description="The term used")
    section_id: str = Field(description="Section where the term is used")
    quote: str = Field(description="Exact quote where the term appears")


class Reference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    from_section: str = Field(description="Section where the reference appears")
    target_raw: str = Field(description="Raw reference text, e.g. 'Section 4.2(b)'")
    target_id: str = Field(description="Normalized section ID, e.g. '4.2(b)'")
    quote: str = Field(description="Exact quote containing the reference")


class Obligation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: ObligationKind = Field(description="Type of obligation")
    subject: str = Field(
        description="Short snake_case label of WHAT the obligation is"
    )
    party: str = Field(description="Who owes the obligation")
    value: float = Field(description="Numeric value of the obligation")
    unit: Unit = Field(description="Unit of the value")
    section_id: str = Field(description="Section where the obligation is stated")
    quote: str = Field(description="Exact quote from contract text")

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, v: str) -> str:
        if not re.match(r"^[a-z_]+$", v):
            raise ValueError("subject must be snake_case lowercase")
        return v

    @property
    def days(self) -> float | None:
        """Return obligation duration normalized to days, or None for non-time units."""
        if self.unit == Unit.DAYS:
            return self.value
        if self.unit == Unit.WEEKS:
            return self.value * 7
        if self.unit == Unit.MONTHS:
            return self.value * 30
        if self.unit == Unit.YEARS:
            return self.value * 365
        return None


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(
        description="Deterministic ID: check_name:sorted_section_ids:quote_hash"
    )
    check_name: str = Field(description="Name of the check that produced this finding")
    severity: Annotated[str, Field(pattern="^(high|medium|low)$")] = Field(
        description="Severity level"
    )
    section_ids: list[str] = Field(
        description="List of section IDs affected by this finding"
    )
    quote: str = Field(description="Source text quote (first supporting quote)")
    explanation: str = Field(
        description="One plain-English sentence explaining the finding"
    )
    quotes: list[str] = Field(default_factory=list, description="All supporting quotes")


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_text: str = Field(description="Original contract text")
    sections: list[Section] = Field(default_factory=list)
    defined_terms: list[DefinedTerm] = Field(default_factory=list)
    term_uses: list[TermUse] = Field(default_factory=list)
    references: list[Reference] = Field(default_factory=list)
    obligations: list[Obligation] = Field(default_factory=list)

    @field_validator("raw_text")
    @classmethod
    def normalize_raw_text(cls, v: str) -> str:
        return re.sub(r"\s+", " ", v.strip())

    @model_validator(mode="after")
    def validate_quotes(self) -> "Contract":
        """Validate every quote is a substring of raw_text after whitespace normalization."""
        normalized = self.raw_text
        for item in self.defined_terms:
            if item.quote not in normalized:
                raise ValueError(
                    f"DefinedTerm '{item.term}' quote not found in raw_text: '{item.quote}'"
                )
        for item in self.term_uses:
            if item.quote not in normalized:
                raise ValueError(
                    f"TermUse quote not found in raw_text: '{item.quote}'"
                )
        for item in self.references:
            if item.quote not in normalized:
                raise ValueError(
                    f"Reference quote not found in raw_text: '{item.quote}'"
                )
        for item in self.obligations:
            if item.quote not in normalized:
                raise ValueError(
                    f"Obligation quote not found in raw_text: '{item.quote}'"
                )
        return self

    @model_validator(mode="after")
    def validate_section_ids_exist(self) -> "Contract":
        """Validate every section_id references an existing section."""
        valid_ids = {s.id for s in self.sections}
        for item in self.defined_terms:
            if item.section_id not in valid_ids:
                raise ValueError(
                    f"DefinedTerm '{item.term}' references unknown section_id: '{item.section_id}'"
                )
        for item in self.term_uses:
            if item.section_id not in valid_ids:
                raise ValueError(
                    f"TermUse references unknown section_id: '{item.section_id}'"
                )
        for item in self.references:
            if item.from_section not in valid_ids:
                raise ValueError(
                    f"Reference from_section not found: '{item.from_section}'"
                )
            if item.target_id not in valid_ids and item.target_id not in {
                s.id for s in self.sections
            }:
                # Allow target_id to reference non-existent section (that's a check's job)
                pass
        for item in self.obligations:
            if item.section_id not in valid_ids:
                raise ValueError(
                    f"Obligation references unknown section_id: '{item.section_id}'"
                )
        return self

    @model_validator(mode="after")
    def validate_section_id_uniqueness(self) -> "Contract":
        """Validate section IDs are unique."""
        section_ids = [s.id for s in self.sections]
        seen = set()
        for sid in section_ids:
            if sid in seen:
                raise ValueError(f"Duplicate section_id found: '{sid}'")
            seen.add(sid)
        return self

    @model_validator(mode="after")
    def compute_finding_ids(self) -> "Contract":
        """Compute deterministic IDs for findings."""
        # This will be called after checks produce findings
        return self