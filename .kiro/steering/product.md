# Product: Contract Compiler

Contract Compiler is a linter for contracts. It extracts a contract into structured data with an LLM, then runs deterministic compiler-style checks (undefined terms, broken section references, conflicting values, impossible termination rights).

It is NOT legal advice and must never say whether a contract is fair or legal. Every finding must cite the exact clause and quote the source text.

## Core Principles

- **Linter, not lawyer**: Only detect structural and consistency issues
- **Traceability**: Every finding must include the exact clause reference and quoted source text
- **Deterministic checks**: All validation rules must be reproducible and stateless

## Rules for Findings

- Every quote must be an exact substring of the source contract (after whitespace
  normalization). Never paraphrase quotes.
- Explanations are one plain-English sentence naming the clause numbers. Never state
  or imply that a contract is legal, illegal, fair, unfair, or a good or bad deal.
- Severity levels: high, medium, low.

## Checks in Scope

1. Undefined terms (medium)
2. Broken section references (high)
3. Conflicting values (high for payment and term length, otherwise medium)
4. Dead termination, where the notice period exceeds the contract term (high)
5. Unused defined terms (low)

Anything beyond these checks is out of scope.