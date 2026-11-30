import type { Contract, Finding } from '../types/contract';

const STOPLIST = new Set([
  'Agreement',
  'Party',
  'Parties',
  'Section',
  'Article',
  'Schedule',
  'Exhibit',
  'Effective Date',
]);

export function runAll(contract: Contract): Finding[] {
  const findings: Finding[] = [];
  
  findings.push(...undefinedTerms(contract));
  findings.push(...brokenReferences(contract));
  findings.push(...conflictingValues(contract));
  findings.push(...deadTermination(contract));
  findings.push(...unusedTerms(contract));
  
  // Deduplicate by ID
  const unique = new Map<string, Finding>();
  findings.forEach((f) => unique.set(f.id, f));
  
  // Sort by severity, then by section order
  const severityOrder: Record<string, number> = { high: 0, medium: 1, low: 2 };
  
  return Array.from(unique.values()).sort((a, b) => {
    const severityDiff = severityOrder[a.severity] - severityOrder[b.severity];
    if (severityDiff !== 0) return severityDiff;
    
    const sectionA = a.section_ids[0] || '';
    const sectionB = b.section_ids[0] || '';
    
    return sectionA.localeCompare(sectionB);
  });
}

function _computeFindingId(
  checkName: string,
  sectionIds: string[],
  quote: string,
): string {
  const sortedIds = [...sectionIds].sort();
  const hash = _md5(quote).substring(0, 8);
  return `${checkName}:${sortedIds.join(',')}:${hash}`;
}

function _md5(text: string): string {
  let hash = 0;
  for (let i = 0; i < text.length; i++) {
    const char = text.charCodeAt(i);
    hash = ((hash << 5) - hash) + char;
    hash = hash & hash;
  }
  return Math.abs(hash).toString(16).padStart(8, '0');
}

function _stripTrailingS(term: string): string {
  if (term.endsWith('s') && term.length > 1) {
    return term.slice(0, -1);
  }
  return term;
}

function _normalizeTerm(term: string): string {
  return term.trim().replace(/^"|"$/g, '');
}

// 1. undefined_terms (medium)
function undefinedTerms(contract: Contract): Finding[] {
  const findings: Finding[] = [];
  const usedTerms = new Map<string, string[]>();
  
  const definedTerms = new Set<string>();
  for (const defTerm of contract.defined_terms) {
    definedTerms.add(_normalizeTerm(defTerm.term));
    definedTerms.add(_stripTrailingS(_normalizeTerm(defTerm.term)));
  }
  
  for (const termUse of contract.term_uses) {
    const normalized = _normalizeTerm(termUse.term);
    const singular = _stripTrailingS(normalized);
    
    const isDefined = definedTerms.has(normalized) || definedTerms.has(singular);
    const isStoplist = STOPLIST.has(normalized) || STOPLIST.has(singular);
    
    if (!isDefined && !isStoplist) {
      if (!usedTerms.has(normalized)) {
        usedTerms.set(normalized, []);
      }
      usedTerms.get(normalized)!.push(termUse.section_id);
    }
  }
  
  for (const [term, sectionIds] of usedTerms) {
    const uniqueSections = Array.from(new Set(sectionIds)).slice(0, 3);
    uniqueSections.sort();
    
    findings.push({
      id: _computeFindingId('undefined_terms', uniqueSections, `Term ${term} is undefined`),
      check_name: 'undefined_terms',
      severity: 'medium',
      section_ids: uniqueSections,
      quote: `Term '${term}' is used but not defined.`,
      explanation: `The term '${term}' appears in sections ${uniqueSections.join(', ')} but is not defined anywhere.`,
    });
  }
  
  return findings;
}

// 2. broken_references (high)
function brokenReferences(contract: Contract): Finding[] {
  const findings: Finding[] = [];
  const validSectionIds = new Set(contract.sections.map((s) => s.id));
  
  for (const ref of contract.references) {
    const target = ref.target_id;
    
    if (validSectionIds.has(target)) {
      continue;
    }
    
    // Check parent prefixes
    const parts = target.split('.');
    let parentExists = false;
    
    for (let i = 0; i < parts.length; i++) {
      const prefix = parts.slice(0, i + 1).join('.');
      if (validSectionIds.has(prefix)) {
        parentExists = true;
        break;
      }
      
      // Check without trailing parenthesized part
      if (prefix.includes('(') && prefix.endsWith(')')) {
        const base = prefix.split('(')[0].trim().replace(/\.$/, '');
        if (validSectionIds.has(base)) {
          parentExists = true;
          break;
        }
      }
    }
    
    if (!parentExists) {
      findings.push({
        id: _computeFindingId('broken_references', [ref.from_section], ref.target_raw),
        check_name: 'broken_references',
        severity: 'high',
        section_ids: [ref.from_section],
        quote: ref.target_raw,
        explanation: `Section ${ref.from_section} references '${ref.target_raw}', but no section with that ID or a matching parent prefix exists.`,
      });
    }
  }
  
  return findings;
}

// 3. conflicting_values (high for payment_due/term_length, otherwise medium)
function conflictingValues(contract: Contract): Finding[] {
  const findings: Finding[] = [];
  const groups = new Map<string, typeof contract.obligations>();
  
  for (const obligation of contract.obligations) {
    const key = `${obligation.kind}:${obligation.subject}:${obligation.party}`;
    if (!groups.has(key)) {
      groups.set(key, []);
    }
    groups.get(key)!.push(obligation);
  }
  
  for (const [key, obligations] of groups) {
    if (obligations.length < 2) {
      continue;
    }
    
    const values = new Map<string, string[]>();
    
    for (const obligation of obligations) {
      let normalizedVal: string;
      if (['days', 'weeks', 'months', 'years'].includes(obligation.unit)) {
        normalizedVal = String(obligation.value);
      } else {
        normalizedVal = String(obligation.value);
      }
      
      if (!values.has(normalizedVal)) {
        values.set(normalizedVal, []);
      }
      values.get(normalizedVal)!.push(obligation.section_id);
    }
    
    if (values.size > 1) {
      const allSectionIds = Array.from(new Set(
        Array.from(values.values()).flat()
      )).sort();
      
      const severity = (obligations[0].kind === 'payment_due' || obligations[0].kind === 'term_length') 
        ? 'high' 
        : 'medium';
      
      findings.push({
        id: _computeFindingId('conflicting_values', allSectionIds, `Conflicting ${obligations[0].kind} values`),
        check_name: 'conflicting_values',
        severity: severity as 'high' | 'medium' | 'low',
        section_ids: allSectionIds,
        quote: `Multiple ${obligations[0].kind} obligations with different values`,
        explanation: `The ${obligations[0].kind} obligation '${obligations[0].subject}' has conflicting values across sections ${allSectionIds.join(', ')} for party ${obligations[0].party}.`,
      });
    }
  }
  
  return findings;
}

// 4. dead_termination (high)
function deadTermination(contract: Contract): Finding[] {
  const findings: Finding[] = [];
  
  const noticePeriods = contract.obligations.filter(
    (o) => o.kind === 'notice_period' && o.subject.toLowerCase().includes('termination')
  );
  
  const termLengths = contract.obligations.filter((o) => o.kind === 'term_length');
  
  for (const notice of noticePeriods) {
    for (const term of termLengths) {
      if (notice.value > term.value) {
        findings.push({
          id: _computeFindingId('dead_termination', [notice.section_id, term.section_id], `Notice exceeds term`),
          check_name: 'dead_termination',
          severity: 'high',
          section_ids: [notice.section_id, term.section_id],
          quote: `Notice period: ${notice.value} days; Term length: ${term.value} days`,
          explanation: `The termination notice period of ${notice.value} days in Section ${notice.section_id} exceeds the contract term of ${term.value} days in Section ${term.section_id}, making the termination right impossible to exercise before the contract expires.`,
        });
      }
    }
  }
  
  return findings;
}

// 5. unused_terms (low)
function unusedTerms(contract: Contract): Finding[] {
  const findings: Finding[] = [];
  const usedTerms = new Set<string>();
  
  for (const termUse of contract.term_uses) {
    usedTerms.add(_normalizeTerm(termUse.term));
    usedTerms.add(_stripTrailingS(_normalizeTerm(termUse.term)));
  }
  
  for (const defTerm of contract.defined_terms) {
    const normalized = _normalizeTerm(defTerm.term);
    const singular = _stripTrailingS(normalized);
    
    const isUsed = usedTerms.has(normalized) || usedTerms.has(singular);
    
    if (!isUsed) {
      findings.push({
        id: _computeFindingId('unused_terms', [defTerm.section_id], `Term ${defTerm.term} is unused`),
        check_name: 'unused_terms',
        severity: 'low',
        section_ids: [defTerm.section_id],
        quote: `"${defTerm.term}" means ${defTerm.definition}`,
        explanation: `The term '${defTerm.term}' is defined in Section ${defTerm.section_id} but is never used anywhere in the contract.`,
      });
    }
  }
  
  return findings;
}