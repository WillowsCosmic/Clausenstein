"""Analysis checks for contract validation. Pure functions with deterministic output."""

import hashlib
import re
from collections import defaultdict
from typing import Dict, List, Set, Tuple

from ..models import Contract, DefinedTerm, Finding, Obligation, ObligationKind, Unit

# Terms that are never reported as undefined. ("Effective Date" is intentionally NOT
# here: if it is used but never defined, that is a real finding.)
STOPLIST: Set[str] = {
    "Agreement",
    "Party",
    "Parties",
    "Section",
    "Article",
    "Schedule",
    "Exhibit",
}


def _compute_finding_id(
    check_name: str,
    section_ids: List[str],
    quote: str,
) -> str:
    """Compute deterministic finding ID."""
    sorted_ids = sorted(section_ids)
    quote_hash = hashlib.md5(quote.encode()).hexdigest()[:8]
    return f"{check_name}:{','.join(sorted_ids)}:{quote_hash}"


def _section_key(section_id: str):
    """Numeric sort key so that 2 < 10 and 5.1 < 5.2."""
    return (
        [int(p) if p.isdigit() else float("inf") for p in section_id.split(".")],
        section_id,
    )


def _where(section_id: str) -> str:
    """Human wording for a section id."""
    return "the preamble" if section_id.lower() == "preamble" else f"Section {section_id}"


def _num(value: float) -> str:
    """Format 90.0 as 90 and 1.5 as 1.5."""
    return f"{value:g}"


def _strip_trailing_s(term: str) -> str:
    """Strip trailing 's' for plural matching, case-sensitive."""
    if term.endswith("s") and len(term) > 1:
        return term[:-1]
    return term


def _normalize_term(term: str) -> str:
    """Normalize term for comparison."""
    return term.strip().strip('"')


def undefined_terms(contract: Contract) -> List[Finding]:
    """Find terms that are used but not defined in the contract."""
    findings: List[Finding] = []
    used_terms: Dict[str, List[str]] = defaultdict(list)  # term -> section_ids
    term_quotes: Dict[str, List[str]] = defaultdict(list)  # term -> quotes

    defined_terms: Set[str] = set()
    for def_term in contract.defined_terms:
        normalized = _normalize_term(def_term.term)
        defined_terms.add(normalized)
        defined_terms.add(_strip_trailing_s(normalized))

    for term_use in contract.term_uses:
        normalized = _normalize_term(term_use.term)
        if normalized in defined_terms or _strip_trailing_s(normalized) in defined_terms:
            continue
        if normalized in STOPLIST or _strip_trailing_s(normalized) in STOPLIST:
            continue
        used_terms[normalized].append(term_use.section_id)
        if term_use.quote not in term_quotes[normalized]:
            term_quotes[normalized].append(term_use.quote)

    for term, section_ids in used_terms.items():
        sorted_sections = sorted(set(section_ids), key=_section_key)[:3]
        quotes = term_quotes[term]
        findings.append(
            Finding(
                id=_compute_finding_id("undefined_terms", sorted_sections, quotes[0]),
                check_name="undefined_terms",
                severity="medium",
                section_ids=sorted_sections,
                quote=quotes[0],
                quotes=quotes,
                explanation=(
                    f"The term '{term}' appears in sections {', '.join(sorted_sections)} "
                    f"but is not defined anywhere in the contract."
                ),
            )
        )

    return findings


def broken_references(contract: Contract) -> List[Finding]:
    """Find references to non-existent sections."""
    findings: List[Finding] = []
    valid_section_ids = {s.id for s in contract.sections}

    for ref in contract.references:
        target = ref.target_id

        if target in valid_section_ids:
            continue

        # A reference to a sub-clause such as "4.2(b)" is accepted when a parent
        # section ("4.2" or "4") exists, because sub-clauses cannot be verified.
        parts = target.split(".")
        parent_exists = False
        for i in range(len(parts)):
            prefix = ".".join(parts[: i + 1])
            if prefix in valid_section_ids:
                parent_exists = True
                break
            if "(" in prefix and prefix.endswith(")"):
                base = prefix.split("(")[0].rstrip(".")
                if base in valid_section_ids:
                    parent_exists = True
                    break

        if not parent_exists:
            findings.append(
                Finding(
                    id=_compute_finding_id(
                        "broken_references", [ref.from_section], ref.target_raw
                    ),
                    check_name="broken_references",
                    severity="high",
                    section_ids=[ref.from_section],
                    quote=ref.target_raw,
                    quotes=[ref.target_raw],
                    explanation=(
                        f"Section {ref.from_section} references '{ref.target_raw}', "
                        f"but no section with that ID or a matching parent prefix exists."
                    ),
                )
            )

    return findings


def conflicting_values(contract: Contract) -> List[Finding]:
    """Find conflicting obligation values within the same kind/subject/party group."""
    findings: List[Finding] = []

    groups: Dict[Tuple[ObligationKind, str, str], List[Obligation]] = defaultdict(list)
    for obl in contract.obligations:
        groups[(obl.kind, obl.subject, obl.party)].append(obl)

    for (kind, subject, party), obligations in groups.items():
        if len(obligations) < 2:
            continue

        values_seen: Dict[str, List[str]] = defaultdict(list)
        for obl in obligations:
            if obl.unit in (Unit.DAYS, Unit.WEEKS, Unit.MONTHS, Unit.YEARS):
                normalized_val = str(obl.days) if obl.days is not None else "none"
            else:
                normalized_val = str(obl.value)
            values_seen[normalized_val].append(obl.section_id)

        if len(values_seen) > 1:
            all_section_ids: Set[str] = set()
            for section_ids in values_seen.values():
                all_section_ids.update(section_ids)
            sorted_sections = sorted(all_section_ids, key=_section_key)

            severity = (
                "high"
                if kind in (ObligationKind.PAYMENT_DUE, ObligationKind.TERM_LENGTH)
                else "medium"
            )

            all_quotes = [obl.quote for obl in obligations]

            findings.append(
                Finding(
                    id=_compute_finding_id(
                        "conflicting_values", sorted_sections, all_quotes[0]
                    ),
                    check_name="conflicting_values",
                    severity=severity,
                    section_ids=sorted_sections,
                    quote=all_quotes[0],
                    quotes=all_quotes,
                    explanation=(
                        f"The {kind.value} obligation '{subject}' has conflicting values "
                        f"across sections {', '.join(sorted_sections)} for party {party}."
                    ),
                )
            )

    return findings


def dead_termination(contract: Contract) -> List[Finding]:
    """Find termination notice periods that exceed contract term length."""
    findings: List[Finding] = []

    notice_periods: List[Obligation] = [
        o
        for o in contract.obligations
        if o.kind == ObligationKind.NOTICE_PERIOD and "termination" in o.subject.lower()
    ]
    term_lengths: List[Obligation] = [
        o for o in contract.obligations if o.kind == ObligationKind.TERM_LENGTH
    ]

    for notice in notice_periods:
        notice_days = notice.days
        if notice_days is None:
            continue

        for term in term_lengths:
            term_days = term.days
            if term_days is None:
                continue

            if notice_days > term_days:
                section_ids = sorted(
                    [notice.section_id, term.section_id], key=_section_key
                )
                findings.append(
                    Finding(
                        id=_compute_finding_id(
                            "dead_termination", section_ids, notice.quote
                        ),
                        check_name="dead_termination",
                        severity="high",
                        section_ids=section_ids,
                        quote=notice.quote,
                        quotes=[notice.quote, term.quote],
                        explanation=(
                            f"The termination notice period of {_num(notice.value)} "
                            f"{notice.unit.value} in {_where(notice.section_id)} exceeds "
                            f"the contract term of {_num(term.value)} {term.unit.value} in "
                            f"{_where(term.section_id)}, making the termination right "
                            f"impossible to exercise before the contract expires."
                        ),
                    )
                )

    return findings


# Party labels such as "Party", "Parties", "Party A", "The Party".
_PARTY_LABEL = re.compile(r"(?:The )?Part(?:y|ies)(?: [A-Z0-9])?")


def _variants(term: str) -> str:
    """Regex alternation matching a term, its plural, and -y -> -ies plurals."""
    forms = [re.escape(term), re.escape(term) + "s"]
    if term.endswith("y"):
        forms.append(re.escape(term[:-1]) + "ies")
    return "(?:" + "|".join(forms) + ")"


def _word_count(term: str, text: str) -> int:
    """Count whole-word occurrences of a term (or its plural) in text."""
    return len(re.findall(rf"\b{_variants(term)}\b", text))


def _is_label_term(dt: DefinedTerm, raw_text: str) -> bool:
    """Party labels and short names defined inline are never reported as unused.

    Covers "Party A" style labels and terms introduced in parentheses, such as
    (the "Client") or ("Agreement"), anywhere in the contract text.
    """
    if _PARTY_LABEL.fullmatch(dt.term.strip()):
        return True
    pattern = rf'\((?:the\s+)?["\u201c]{re.escape(dt.term)}["\u201d]\)'
    return bool(re.search(pattern, raw_text, re.IGNORECASE))


def unused_terms(contract: Contract) -> List[Finding]:
    """Find defined terms that are never used outside their own definition.

    Searches the contract text itself, so it does not depend on the LLM having
    listed every use in term_uses.
    """
    findings: List[Finding] = []

    for dt in contract.defined_terms:
        if _is_label_term(dt, contract.raw_text):
            continue

        uses_outside_definition = _word_count(dt.term, contract.raw_text) - _word_count(
            dt.term, dt.quote
        )
        if uses_outside_definition > 0:
            continue

        findings.append(
            Finding(
                id=_compute_finding_id("unused_terms", [dt.section_id], dt.quote),
                check_name="unused_terms",
                severity="low",
                section_ids=[dt.section_id],
                quote=dt.quote,
                quotes=[dt.quote],
                explanation=(
                    f"The term '{dt.term}' is defined in {_where(dt.section_id)} "
                    f"but is never used anywhere in the contract."
                ),
            )
        )

    return findings


def run_all(contract: Contract) -> List[Finding]:
    """Run all checks and return sorted, deduplicated findings."""
    all_findings: List[Finding] = []
    all_findings.extend(undefined_terms(contract))
    all_findings.extend(broken_references(contract))
    all_findings.extend(conflicting_values(contract))
    all_findings.extend(dead_termination(contract))
    all_findings.extend(unused_terms(contract))

    unique_findings: Dict[str, Finding] = {}
    for finding in all_findings:
        if finding.id not in unique_findings:
            unique_findings[finding.id] = finding

    severity_order = {"high": 0, "medium": 1, "low": 2}

    def sort_key(f: Finding):
        first_section = f.section_ids[0] if f.section_ids else ""
        return (severity_order.get(f.severity, 3), _section_key(first_section))

    return sorted(unique_findings.values(), key=sort_key)