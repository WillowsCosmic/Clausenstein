"""FastAPI endpoints for Contract Compiler."""

import os
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Optional

import pdfplumber
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Add workspace root to path (for standalone uvicorn run)
workspace_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(workspace_root))

from backend.extract import extract_from_text, extract_from_pdf
from backend.checks import run_all

app = FastAPI(title="Contract Compiler API")

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeRequest(BaseModel):
    text: str
    is_pdf: bool = False


class AnalyzeResponse(BaseModel):
    contract_id: str
    contract: dict
    findings: list[dict]


class AskRequest(BaseModel):
    contract: dict
    findings: list[dict]
    question: str


class AskResponse(BaseModel):
    answer: str


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze_text(request: AnalyzeRequest):
    """Analyze a contract and return findings."""
    try:
        if request.is_pdf:
            # Handle PDF upload (in real implementation, use file upload)
            raise HTTPException(status_code=400, detail="PDF upload not supported in this endpoint. Use file upload endpoint.")

        # Extract contract data
        contract = extract_from_text(request.text)

        # Run all checks
        findings = run_all(contract)

        return AnalyzeResponse(
            contract_id=str(uuid.uuid4()),
            contract=contract.model_dump(),
            findings=[f.model_dump() for f in findings],
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/analyze-file")
async def analyze_file(
    file: UploadFile = File(...),
    text: Optional[str] = Form(None),
):
    """Analyze a contract from text or PDF file."""
    try:
        content_type = file.content_type or ""

        if content_type == "application/pdf" or file.filename.endswith(".pdf"):
            # Handle PDF
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
                tmp.write(await file.read())
                tmp_path = tmp.name

            try:
                contract = extract_from_pdf(tmp_path)
            finally:
                Path(tmp_path).unlink(missing_ok=True)
        elif content_type.startswith("text/") or file.filename.endswith(".txt"):
            # Handle text file
            file_content = await file.read()
            text = file_content.decode("utf-8")
            contract = extract_from_text(text)
        elif text:
            # Fallback to text parameter
            contract = extract_from_text(text)
        else:
            raise HTTPException(status_code=400, detail="No text or file provided")

        # Run all checks
        findings = run_all(contract)

        return AnalyzeResponse(
            contract_id=str(uuid.uuid4()),
            contract=contract.model_dump(),
            findings=[f.model_dump() for f in findings],
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/ask", response_model=AskResponse)
def ask_question(request: AskRequest):
    """Answer a question about a contract and its findings."""
    try:
        # Basic Q&A implementation - in production, use LLM with context
        question = request.question.lower()

        contract = request.contract
        findings = request.findings

        # Count findings by severity
        high_count = sum(1 for f in findings if f.get("severity") == "high")
        medium_count = sum(1 for f in findings if f.get("severity") == "medium")
        low_count = sum(1 for f in findings if f.get("severity") == "low")

        # Generate answer based on question type
        if "findings" in question or "issues" in question:
            if findings:
                answer = (
                    f"The contract analysis found {len(findings)} issues: "
                    f"{high_count} high severity, {medium_count} medium severity, "
                    f"and {low_count} low severity."
                )
            else:
                answer = "No issues were found in the contract analysis."

        elif "severity" in question:
            answer = (
                f"Summary of findings: {high_count} high, {medium_count} medium, "
                f"{low_count} low severity issues."
            )

        elif "undefined" in question:
            undefined_findings = [f for f in findings if f.get("check_name") == "undefined_terms"]
            if undefined_findings:
                terms = ", ".join([f.get("explanation", "") for f in undefined_findings])
                answer = f"Undefined terms found: {terms}"
            else:
                answer = "No undefined terms found in the contract."

        elif "conflict" in question:
            conflict_findings = [f for f in findings if f.get("check_name") == "conflicting_values"]
            if conflict_findings:
                answer = f"Found {len(conflict_findings)} conflicting value issues."
            else:
                answer = "No conflicting values found in the contract."

        elif "dead" in question or "termination" in question:
            dead_findings = [f for f in findings if f.get("check_name") == "dead_termination"]
            if dead_findings:
                answer = "Found termination rights that may be unworkable due to term length constraints."
            else:
                answer = "No termination rights issues found."

        elif "unused" in question:
            unused_findings = [f for f in findings if f.get("check_name") == "unused_terms"]
            if unused_findings:
                answer = f"Found {len(unused_findings)} unused defined terms."
            else:
                answer = "No unused defined terms found."

        elif "reference" in question or "broken" in question:
            ref_findings = [f for f in findings if f.get("check_name") == "broken_references"]
            if ref_findings:
                answer = f"Found {len(ref_findings)} broken section references."
            else:
                answer = "All section references are valid."

        elif "summary" in question:
            answer = (
                f"Contract has {len(contract.get('sections', []))} sections and "
                f"{len(contract.get('defined_terms', []))} defined terms. "
                f"Analysis found {len(findings)} issues overall."
            )

        else:
            answer = (
                f"I analyzed the contract and found {len(findings)} issues. "
                f"For more details, review the findings by severity: "
                f"{high_count} high, {medium_count} medium, {low_count} low."
            )

        return AskResponse(answer=answer)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}