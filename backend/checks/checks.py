"""Analysis checks for contract validation. Pure functions with deterministic output."""

import hashlib
from typing import List, Dict, Set, Tuple
from collections import defaultdict

from ..models import Contract, Finding, Obligation, Unit, TermUse, DefinedTerm

# Built-in stoplist - ignore these terms even if not explicitly defined
STOPLIST: Set[str] = {
    "Agreement",
    "Party",
    "Parties",
    "Section",
    "Article",
    "Schedule",
    "Exhibit",
    "Effective Date",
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


def _strip_trailing_s(term: str) -> str:
    """Strip trailing 's' for plural matching, case-sensitive."""
    if term.endswith("s") and len(term) > 1:
        return term[:-1]
    return term


def _normalize_term(term: str) -> str:
    """Normalize term for comparison."""
    return term.strip().strip('"')


def _is_party_label(term: str, contract: Contract) -> bool:
    """Check if a term is a party label (defined in terms and used as Party A/B)."""
    normalized = _normalize_term(term)
    singular = _strip_trailing_s(normalized)
    plural = normalized + "s" if not normalized.endswith("s") else normalized
    
    # Check if this term matches known party label patterns
    party_patterns = ["Party A", "Party B", "Party C", "The Party", "Parties", "Party"]
    if normalized in party_patterns or singular in party_patterns:
        return True
    
    # Check if this term appears in term_uses (i.e., is actually used as a party)
    # This includes both exact match and plural/singular variants
    for term_use in contract.term_uses:
        use_norm = _normalize_term(term_use.term)
        use_singular = _strip_trailing_s(use_norm)
        if (
            use_norm == normalized
            or use_singular == normalized
            or use_norm == singular
            or use_singular == singular
        ):
            return True
    return False


def undefined_terms(contract: Contract) -> List[Finding]:
    """Find terms that are used but not defined in the contract."""
    findings: List[Finding] = []
    used_terms: Dict[str, List[str]] = defaultdict(list)  # term -> section_ids

    # Collect all defined terms (with stoplist applied)
    defined_terms: Set[str] = set()
    for def_term in contract.defined_terms:
        normalized = _normalize_term(def_term.term)
        # Add both original and stoplist stripped version
        defined_terms.add(normalized)
        defined_terms.add(_strip_trailing_s(normalized))

    # Collect term uses with their sections
    for term_use in contract.term_uses:
        normalized = _normalize_term(term_use.term)
        # Check if this term or its singular form is defined
        is_defined = (
            normalized in defined_terms
            or _strip_trailing_s(normalized) in defined_terms
        )

        if not is_defined:
            # Check if it's in stoplist
            is_stoplist = normalized in STOPLIST or _strip_trailing_s(normalized) in STOPLIST

            if not is_stoplist:
                section_id = term_use.section_id
                used_terms[normalized].append(section_id)

    # Generate findings for undefined terms
    for term, section_ids in used_terms.items():
        unique_sections = list(set(section_ids))
        # Sort sections for determinism
        sorted_sections = sorted(unique_sections, key=lambda x: (
            [int(p) if p.isdigit() else float('inf') for p in x.split('.')],
            x
        ))[:3]  # Limit to 3 sections

        finding = Finding(
            id=_compute_finding_id(
                "undefined_terms",
                sorted_sections,
                f"Term '{term}' is used but not defined",
            ),
            check_name="undefined_terms",
            severity="medium",
            section_ids=sorted_sections,
            quote=f"Term '{term}' is used in the contract but not defined.",
            explanation=f"The term '{term}' appears in sections {', '.join(sorted_sections)} but is not defined anywhere in the contract.",
        )
        findings.append(finding)

    return findings


def broken_references(contract: Contract) -> List[Finding]:
    """Find references to non-existent sections."""
    findings: List[Finding] = []
    valid_section_ids = {s.id for s in contract.sections}

    for ref in contract.references:
        target = ref.target_id

        # Check if target exists exactly
        if target in valid_section_ids:
            continue

        # Check if any parent prefix exists (for subsections like "4.2(b)")
        # Split by '.' and check each prefix, but handle parenthesized subsections
        parts = target.split(".")
        parent_exists = False
        
        # Build prefixes incrementally
        for i in range(len(parts)):
            prefix = ".".join(parts[: i + 1])
            if prefix in valid_section_ids:
                parent_exists = True
                break
            
            # Also check if prefix without trailing parenthesized part exists
            # e.g., "4.2(b)" -> check "4.2" by removing "(...)" from last part
            if "(" in prefix and prefix.endswith(")"):
                base = prefix.split("(")[0].rstrip(".")
                if base in valid_section_ids:
                    parent_exists = True
                    break

        if not parent_exists:
            # No matching section or parent found
            finding = Finding(
                id=_compute_finding_id(
                    "broken_references",
                    [ref.from_section],
                    ref.target_raw,
                ),
                check_name="broken_references",
                severity="high",
                section_ids=[ref.from_section],
                quote=ref.target_raw,
                explanation=f"Section {ref.from_section} references '{ref.target_raw}', but no section with that ID or a matching parent prefix exists.",
            )
            findings.append(finding)

    return findings


def conflicting_values(contract: Contract) -> List[Finding]:
    """Find conflicting obligation values within the same kind/subject/party group."""
    findings: List[Finding] = []

    # Group obligations by (kind, subject, party)
    groups: Dict[Tuple[str, str, str], List[Obligation]] = defaultdict(list)
    for obl in contract.obligations:
        key = (obl.kind, obl.subject, obl.party)
        groups[key].append(obl)

    # Check each group for conflicts
    for (kind, subject, party), obligations in groups.items():
        if len(obligations) < 2:
            continue

        # Compute normalized values
        values_seen: Dict[str, List[str]] = defaultdict(list)
        for obl in obligations:
            if obl.unit in (Unit.DAYS, Unit.WEEKS, Unit.MONTHS, Unit.YEARS):
                normalized_val = str(obl.days) if obl.days is not None else "none"
            else:
                normalized_val = str(obl.value)

            values_seen[normalized_val].append(obl.section_id)

        # Check for multiple distinct values
        if len(values_seen) > 1:
            # Collect all section IDs with conflicting values
            all_section_ids = set()
            for section_ids in values_seen.values():
                all_section_ids.update(section_ids)

            sorted_sections = sorted(
                all_section_ids,
                key=lambda x: (
                    [int(p) if p.isdigit() else float('inf') for p in x.split('.')],
                    x
                ),
            )

            # Determine severity based on kind
            severity = "high" if kind in ("payment_due", "term_length") else "medium"

            finding = Finding(
                id=_compute_finding_id(
                    "conflicting_values",
                    sorted_sections,
                    f"Conflicting {kind} values for {subject}",
                ),
                check_name="conflicting_values",
                severity=severity,
                section_ids=sorted_sections,
                quote=f"Multiple {kind} obligations for {subject} with different values",
                explanation=f"The {kind} obligation '{subject}' has conflicting values across sections {', '.join(sorted_sections)} for party {party}.",
            )
            findings.append(finding)

    return findings


def dead_termination(contract: Contract) -> List[Finding]:
    """Find termination notice periods that exceed contract term length."""
    findings: List[Finding] = []

    # Find notice_period obligations (termination-related)
    notice_periods: List[Obligation] = []
    for obl in contract.obligations:
        if obl.kind == "notice_period" and "termination" in obl.subject.lower():
            notice_periods.append(obl)

    # Find term_length obligations
    term_lengths: List[Obligation] = []
    for obl in contract.obligations:
        if obl.kind == "term_length":
            term_lengths.append(obl)

    # Check each notice period against each term length
    for notice in notice_periods:
        notice_days = notice.days
        if notice_days is None:
            continue

        for term in term_lengths:
            term_days = term.days
            if term_days is None:
                continue

            if notice_days > term_days:
                finding = Finding(
                    id=_compute_finding_id(
                        "dead_termination",
                        [notice.section_id, term.section_id],
                        f"Notice {notice_days} days > Term {term_days} days",
                    ),
                    check_name="dead_termination",
                    severity="high",
                    section_ids=[notice.section_id, term.section_id],
                    quote=f"Termination notice: {notice_days} days; Contract term: {term_days} days",
                    explanation=f"The termination notice period of {notice_days} days in Section {notice.section_id} exceeds the contract term of {term_days} days in Section {term.section_id}, making the termination right impossible to exercise before the contract expires.",
                )
                findings.append(finding)

    return findings


def unused_terms(contract: Contract) -> List[Finding]:
    """Find defined terms that are never used in the contract."""
    findings: List[Finding] = []

    # Collect all used terms
    used_terms: Set[str] = set()
    for term_use in contract.term_uses:
        normalized = _normalize_term(term_use.term)
        used_terms.add(normalized)
        # Also add singular form for comparison
        used_terms.add(_strip_trailing_s(normalized))

    # Check each defined term
    for def_term in contract.defined_terms:
        normalized = _normalize_term(def_term.term)

        # Check if term is used (exact or plural/singular match)
        is_used = (
            normalized in used_terms
            or _strip_trailing_s(normalized) in used_terms
        )

        if not is_used:
            # Check if it's a party label (should be ignored)
            if _is_party_label(def_term.term, contract):
                continue

            finding = Finding(
                id=_compute_finding_id(
                    "unused_terms",
                    [def_term.section_id],
                    f"Term '{def_term.term}' is defined but not used",
                ),
                check_name="unused_terms",
                severity="low",
                section_ids=[def_term.section_id],
                quote=f"\"{def_term.term}\" means {def_term.definition}",
                explanation=f"The term '{def_term.term}' is defined in Section {def_term.section_id} but is never used anywhere in the contract.",
            )
            findings.append(finding)

    return findings


def run_all(contract: Contract) -> List[Finding]:
    """Run all checks and return sorted, deduplicated findings."""
    all_findings: List[Finding] = []

    # Run all checks
    all_findings.extend(undefined_terms(contract))
    all_findings.extend(broken_references(contract))
    all_findings.extend(conflicting_values(contract))
    all_findings.extend(dead_termination(contract))
    all_findings.extend(unused_terms(contract))

    # Deduplicate by ID
    unique_findings: Dict[str, Finding] = {}
    for finding in all_findings:
        if finding.id not in unique_findings:
            unique_findings[finding.id] = finding

    # Sort by severity, then by first section order
    severity_order = {"high": 0, "medium": 1, "low": 2}

    def sort_key(f: Finding) -> Tuple[int, str]:
        severity_rank = severity_order.get(f.severity, 3)
        first_section = f.section_ids[0] if f.section_ids else ""
        return (severity_rank, first_section)

    sorted_findings = sorted(unique_findings.values(), key=sort_key)

    return sorted_findings