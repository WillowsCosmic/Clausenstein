"""Contract extraction from text and PDF with Gemini LLM and caching."""

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Optional

import pdfplumber
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from ..models import Contract, Section, DefinedTerm, TermUse, Reference, Obligation
from ..checks.checks import STOPLIST

ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(ENV_PATH)

CACHE_DIR = Path(__file__).parent / ".cache"
CACHE_DIR.mkdir(exist_ok=True)

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY not set in environment variables")


def _get_client() -> genai.Client:
    """Create a Gemini SDK client with 30 second timeout and max 1 retry."""
    return genai.Client(
        api_key=GEMINI_API_KEY,
        http_options=types.HttpOptions(
            timeout=120000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )


def _hash_text(text: str) -> str:
    """Compute content hash for caching."""
    normalized = re.sub(r"\s+", " ", text.strip())
    return hashlib.md5(normalized.encode()).hexdigest()


def _get_cache_path(text: str) -> Path:
    """Get cache file path for given text."""
    return CACHE_DIR / f"{_hash_text(text)}.json"


def _read_cache(text: str) -> Optional[dict]:
    """Read cached extraction result if exists."""
    cache_path = _get_cache_path(text)
    if cache_path.exists():
        with open(cache_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def _write_cache(text: str, contract_data: dict) -> None:
    """Write extraction result to cache."""
    cache_path = _get_cache_path(text)
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(contract_data, f, indent=2)


def _call_llm(prompt: str, system_prompt: str) -> dict:
    """Call Gemini with structured JSON output and error handling."""
    client = _get_client()

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[types.Content(role="user", parts=[types.Part.from_text(text=prompt)])],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_json_schema=Contract.model_json_schema(),
                temperature=0.0,
                system_instruction=system_prompt,
            ),
        )
        if not response.text:
            raise ValueError(f"Empty response returned from {GEMINI_MODEL}.")
        return json.loads(response.text)
    except errors.APIError as e:
        # Check for timeout/quota errors by code
        if e.code in (408, 429, 504):  # 408=Timeout, 429=Quota, 504=Gateway timeout
            if e.code == 429:
                raise RuntimeError("Gemini quota exhausted") from e
            raise RuntimeError("Gemini request timed out after 30 seconds") from e
        raise RuntimeError(f"Gemini API error: {e.message or e}") from e


def _parse_sections_with_offsets(text: str) -> list[Section]:
    """Parse raw text into sections with computed offsets using heuristics."""
    sections = []
    
    # Try to find numbered sections
    # Handles patterns like: "1.", "2.1", "Section 3", "Article II", "(a)"
    section_pattern = r"""
        (?:(?:^|\n)\s*)                    # Start of line
        (Section\s+)?                      # Optional "Section" prefix
        (?:                                # Numbering patterns:
            \d+[a-zA-Z]?\.?                 # 1., 2, 2a.
            (?:\.\d+)*                      # .1, .2.3, etc.
            |
            [A-Z]+\.                        # Article II.
            |
            \(?[a-z]+\)?                    # (a), (b), etc.
        )
        \s*
        (.*?)(?=\n(?=\s*(?:Section\s+)?\d+|[A-Z]+\(|\(\s*[a-z]+\s*\))|\n\s*Section\s+\d+|\n\s*$)
    """
    
    # Simpler approach: split on section markers and compute offsets
    # Find all section headers
    header_patterns = [
        r'(Section\s+\d+(?:\.\d+)*[a-zA-Z]?\.)\s*(.*?)(?=\nSection\s+\d+|\n\s*Section\s+|\Z)',
        r'(Article\s+[A-Z]+\.?)\s*(.*?)(?=\nArticle\s+[A-Z]+|\n\s*Section\s+|\Z)',
        r'(\(\s*[a-z]+\s*\))\s*(.*?)(?=\(\s*[a-z]+\s*\)|\Z)',
    ]
    
    # Find sections using simpler pattern first
    section_matcher = re.finditer(
        r'(Section\s+\d+(?:\.\d+)*[a-zA-Z]?\.)\s*(.*?)(?=\nSection\s+\d+|\n\s*$)',
        text,
        re.DOTALL
    )
    
    for match in section_matcher:
        section_header = match.group(1).strip()
        section_text = match.group(2).strip()
        start = match.start()
        
        # Compute end as start + length of text
        end = start + len(section_header) + len(section_text)
        
        # Extract section ID
        section_id = re.sub(r'Section\s*', '', section_header).strip().rstrip('.')
        
        sections.append(
            Section(
                id=section_id,
                title=None,
                text=section_text,
                start=start,
                end=end,
            )
        )
    
    # If no numbered sections found, use paragraph-based splitting
    if not sections:
        # Try to find any numbered sections with different patterns
        all_section_matches = list(re.finditer(
            r'(Section\s+\d+(?:\.\d+)*)\s+(.*?)(?=\n\s*(?:Section\s+\d+|\(\s*[a-z]+\s*\)|\Z))',
            text,
            re.DOTALL | re.IGNORECASE
        ))
        
        if all_section_matches:
            sections = []
            for match in all_section_matches:
                section_header = match.group(1).strip()
                section_text = match.group(2).strip()
                start = match.start()
                end = start + len(section_header) + len(section_text)
                section_id = re.sub(r'Section\s*', '', section_header).strip().rstrip('.')
                
                sections.append(
                    Section(
                        id=section_id,
                        title=None,
                        text=section_text,
                        start=start,
                        end=end,
                    )
                )
    
    # If still no sections, create a single-section contract
    if not sections:
        sections.append(
            Section(
                id="1",
                title=None,
                text=text.strip(),
                start=0,
                end=len(text),
            )
        )
    
    # Recompute offsets for all sections
    for i, section in enumerate(sections):
        # Find the actual position of this section's text
        section_text_normalized = re.sub(r'\s+', ' ', section.text)
        search_text = re.sub(r'\s+', ' ', text[section.start:])
        idx = search_text.find(section_text_normalized)
        if idx >= 0:
            section.start = section.start + idx
            section.end = section.start + len(section_text_normalized)
    
    return sections


def extract_from_text(text: str, max_retries: int = 1) -> Contract:
    """Extract contract data from text using Gemini. Raises on failure."""
    # Read prompt
    prompt_path = Path(__file__).parent / "prompt.md"
    with open(prompt_path, "r", encoding="utf-8") as f:
        system_prompt = f.read().strip()

    # Build prompt for extraction
    # Note: We don't ask LLM to output offsets - we compute them in code
    prompt_text = f"""Extract contract data from the following text.
Ensure every `quote` is an exact substring of the original text, and set `raw_text` to the exact input text.

Allowed obligation `kind` values: payment_due, notice_period, term_length, deadline.
Allowed obligation `unit` values: days, weeks, months, years, percent, currency.

IMPORTANT: Do NOT include start/end offsets or raw_text in your response. These will be computed by the extractor.

Text:
{text}"""

    cached = _read_cache(text)
    if cached:
        # Verify cached data is valid (might be missing offsets computation)
        contract = Contract(**cached)
        # If cached contract has empty offsets or missing data, re-extract
        return contract

    for attempt in range(max_retries + 1):
        try:
            result = _call_llm(prompt_text, system_prompt)
            result["raw_text"] = text

            # Parse sections and compute offsets from raw_text
            sections = _parse_sections_with_offsets(text)
            
            # Map LLM sections to computed sections by finding matching text
            # For each section in result, try to find matching offset
            if "sections" in result:
                for result_section in result["sections"]:
                    # Find this section's text in the original
                    section_text_normalized = re.sub(r'\s+', ' ', result_section.get("text", ""))
                    search_start = 0
                    while True:
                        idx = text[search_start:].find(section_text_normalized)
                        if idx == -1:
                            break
                        actual_start = search_start + idx
                        actual_end = actual_start + len(section_text_normalized)
                        
                        # Check if this is in the right section context
                        result_section["start"] = actual_start
                        result_section["end"] = actual_end
                        break
                
                # For any sections still without offsets, compute them
                for result_section in result["sections"]:
                    if "start" not in result_section or "end" not in result_section:
                        section_text = result_section["text"]
                        section_text_normalized = re.sub(r'\s+', ' ', section_text)
                        idx = text.find(section_text_normalized)
                        if idx >= 0:
                            result_section["start"] = idx
                            result_section["end"] = idx + len(section_text_normalized)

            contract = Contract(**result)
            _write_cache(text, contract.model_dump())
            return contract

        except Exception as e:
            # Raise immediately - no fallback
            raise RuntimeError(f"Gemini extraction failed: {e}") from e

    raise RuntimeError("Extraction failed after all retries")


def extract_from_pdf(pdf_path: str) -> Contract:
    """Extract contract data from PDF file."""
    with pdfplumber.open(pdf_path) as pdf:
        text = "\n".join([page.extract_text() or "" for page in pdf.pages])

    return extract_from_text(text)


def extract(source: str, is_pdf: bool = False) -> Contract:
    """Extract contract data from text or PDF."""
    if is_pdf:
        return extract_from_pdf(source)
    return extract_from_text(source)
