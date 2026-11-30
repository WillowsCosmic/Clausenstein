# Technology Stack

## Backend
- Python 3.11
- FastAPI
- Pydantic v2
- pytest for testing
- Type hints everywhere

## Frontend
- Next.js
- TypeScript

## Architecture

- **Checks are pure functions**: Takes validated JSON input, returns a list of Finding objects
- **No LLM calls inside checks**: LLM is only used for initial extraction
- **Strict separation**: Extraction (LLM-dependent) and validation (deterministic) are distinct phases

## Libraries

- PDF input: pdfplumber
- CLI: Typer
- PDF report: Jinja2 HTML template rendered with WeasyPrint (deterministic layout)
- Frontend: Next.js App Router, Tailwind, React Flow for the reference graph

## Rules

- Model names and API keys come from environment variables, never hardcoded.
- Extraction uses low temperature and its results are cached on disk by content hash.
- Tests make no network calls. They use saved JSON fixtures and run in under 2 seconds.
- Extraction output must pass Pydantic validation, including the quote-substring
  check, before any check runs. On failure, retry once with the error message.