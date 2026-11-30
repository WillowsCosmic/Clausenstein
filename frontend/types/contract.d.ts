export interface Section {
  id: string;
  title: string | null;
  text: string;
  start: number;
  end: number;
}

export interface DefinedTerm {
  term: string;
  definition: string;
  section_id: string;
  quote: string;
}

export interface TermUse {
  term: string;
  section_id: string;
  quote: string;
}

export interface Reference {
  from_section: string;
  target_raw: string;
  target_id: string;
  quote: string;
}

export interface Obligation {
  kind: string;
  subject: string;
  party: string;
  value: number;
  unit: string;
  section_id: string;
  quote: string;
}

export interface Finding {
  id: string;
  check_name: string;
  severity: 'high' | 'medium' | 'low';
  section_ids: string[];
  quote: string;
  explanation: string;
}

export interface Contract {
  raw_text: string;
  sections: Section[];
  defined_terms: DefinedTerm[];
  term_uses: TermUse[];
  references: Reference[];
  obligations: Obligation[];
}