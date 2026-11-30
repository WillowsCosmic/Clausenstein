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
FALLBACK_MODELS = [
    GEMINI_MODEL,
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
]

if not GEMINI_API_KEY:
    print("Warning: GEMINI_API_KEY not set in environment variables")


def _get_client() -> genai.Client:
    """Create a Gemini SDK client with fast-fail retry options."""
    return genai.Client(
        api_key=GEMINI_API_KEY,
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=2)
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


def _call_llm(prompt: str) -> dict:
    """Call Gemini with structured JSON output and automatic model fallback."""
    client = _get_client()
    last_error = None

    for model in dict.fromkeys(FALLBACK_MODELS):
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_json_schema=Contract.model_json_schema(),
                    temperature=0.0,
                ),
            )
            if not response.text:
                raise ValueError(f"Empty response returned from {model}.")
            return json.loads(response.text)
        except errors.APIError as e:
            last_error = e
            if e.code in (404, 429, 503):
                continue
            raise

    raise last_error

def _parse_sections(text: str) -> list[Section]:
    """Parse raw text into sections using simple heuristics."""
    sections = []
    section_pattern = r"(?:^|\n)(Section\s+\d+\.?)\s*(.*?)(?=\nSection\s+\d+\.?|\n|$)"

    for match in re.finditer(section_pattern, text, re.IGNORECASE | re.DOTALL):
        section_num = match.group(1).strip()
        section_text = match.group(2).strip()
        start = match.start()
        end = match.end()

        sections.append(
            Section(
                id=section_num.replace("Section", "").strip().rstrip("."),
                title=None,
                text=section_text,
                start=start,
                end=end,
            )
        )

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

    return sections


def _fallback_parse(text: str) -> Contract:
    """Fallback extraction when Gemini is unavailable."""
    sections = _parse_sections(text)

    defined_terms = []
    term_pattern = r'"([^"]+)"\s+(?:means|refers to)\s+([^.]+)'
    for match in re.finditer(term_pattern, text, re.IGNORECASE):
        defined_terms.append(
            DefinedTerm(
                term=match.group(1),
                definition=match.group(2).strip(),
                section_id="1",
                quote=match.group(0),
            )
        )

    term_uses = []
    defined_term_names = {dt.term for dt in defined_terms}

    cap_pattern = r"\b([A-Z][a-z]+(?:\s+[A-Za-z]+)*)\b"
    for match in re.finditer(cap_pattern, text):
        term = match.group(1)
        if term in defined_term_names:
            section_id = "1"
            for section in sections:
                if section.start <= match.start() <= section.end:
                    section_id = section.id
                    break

            if not any(tu.term == term for tu in term_uses):
                term_uses.append(
                    TermUse(
                        term=term,
                        section_id=section_id,
                        quote=term,
                    )
                )

    return Contract(
        raw_text=text,
        sections=sections,
        defined_terms=defined_terms,
        term_uses=term_uses,
        references=[],
        obligations=[],
    )


def extract_from_text(text: str, max_retries: int = 1) -> Contract:
    """Extract contract data from text using Gemini with fallback."""
    cached = _read_cache(text)
    if cached:
        return Contract(**cached)

    prompt = f"""Extract contract data from the following text.
Ensure every `quote` is an exact substring of the original text, and set `raw_text` to the exact input text.

Allowed obligation `kind` values: payment_due, notice_period, term_length, deadline.
Allowed obligation `unit` values: days, weeks, months, years, percent, currency.

Text:
{text}"""

    for attempt in range(max_retries + 1):
        try:
            if not GEMINI_API_KEY:
                return _fallback_parse(text)

            result = _call_llm(prompt)
            result["raw_text"] = text

            contract = Contract(**result)
            _write_cache(text, contract.model_dump())
            return contract

        except Exception as e:
            if attempt == max_retries:
                print(f"Warning: Gemini extraction failed ({e}), using regex fallback.")
                return _fallback_parse(text)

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
