import type { Contract } from '../types/contract';

export function extractFromText(text: string): Contract {
  const sections = _parseSections(text);
  const definedTerms = _extractDefinedTerms(text);
  const termUses = _extractTermUses(text, definedTerms);
  
  return {
    raw_text: text,
    sections,
    defined_terms: definedTerms,
    term_uses: termUses,
    references: [],
    obligations: [],
  };
}

function _extractTermUses(text: string, definedTerms: {term: string}[]): Contract['term_uses'] {
  const uses: Contract['term_uses'] = [];
  const definedTermNames = new Set(definedTerms.map(t => t.term));
  
  // Find capitalized terms in text
  const termPattern = /\b([A-Z][a-z]+(?:\s+[A-Za-z]+)*)\b/g;
  let match: RegExpExecArray | null;
  
  while ((match = termPattern.exec(text)) !== null) {
    const term = match[1];
    
    // Only include terms that are defined
    if (definedTermNames.has(term)) {
      uses.push({
        term,
        section_id: '1',  // Simplified - would need proper section detection
        quote: term,
      });
    }
  }
  
  return uses;
}

function _parseSections(text: string): Contract['sections'] {
  const sections: Contract['sections'] = [];
  const sectionPattern = new RegExp('(?:^|\\n)(Section\\s+\\d+\\.?)\\s*(.*?)(?=\\nSection\\s+\\d+\\.?|\\n|$)', 'gi');
  
  for (const match of text.matchAll(sectionPattern)) {
    const sectionNum = match[1].trim();
    const sectionText = match[2].trim();
    const start = match.index ?? 0;
    const end = start + match[0].length;
    
    sections.push({
      id: sectionNum.replace('Section', '').trim().replace(/\.$/, ''),
      title: null,
      text: sectionText,
      start,
      end,
    });
  }
  
  if (sections.length === 0) {
    sections.push({
      id: '1',
      title: null,
      text: text.trim(),
      start: 0,
      end: text.length,
    });
  }
  
  return sections;
}

function _extractDefinedTerms(text: string): Contract['defined_terms'] {
  const terms: Contract['defined_terms'] = [];
  const termPattern = /"([^"]+)"\s+(?:means|refers to)\s+([^.\n]+)/gi;
  
  for (const match of text.matchAll(termPattern)) {
    terms.push({
      term: match[1],
      definition: match[2].trim(),
      section_id: '1',
      quote: match[0],
    });
  }
  
  return terms;
}