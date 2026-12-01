#!/usr/bin/env python3
"""Phase 1 verification script for Contract Compiler."""

import json
import os
import re
import sys
import urllib.request
import urllib.error
from pathlib import Path

API_URL = "http://localhost:8000"
SAMPLES_DIR = Path(__file__).parent.parent / "samples"
FILES_DIR = Path(__file__).parent.parent / "files"
EXPECTED_FINDINGS_FILE = FILES_DIR / "expected_findings.json"


def load_file(path):
    """Load text file content."""
    with open(path, "r") as f:
        return f.read()


def normalize_text(text):
    """Normalize text for quote comparison."""
    return re.sub(r"\s+", " ", text.strip())


def post_analyze(text, is_pdf=False):
    """POST to /analyze endpoint."""
    url = f"{API_URL}/analyze"
    data = json.dumps({"text": text, "is_pdf": is_pdf}).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return {"error": str(e.code), "detail": e.read().decode("utf-8")}


def check_findings(contract, findings, expected_findings, sample_name):
    """Compare actual findings against expected findings."""
    passed = True
    expected_count = len(expected_findings)
    actual_count = len(findings)

    # Check exact count match
    if expected_count != actual_count:
        print(f"  COUNT MISMATCH: Expected {expected_count} findings, got {actual_count}")
        passed = False

    # Match expected findings by check_name and section_ids
    unmatched_expected = []
    for exp in expected_findings:
        found = False
        for act in findings:
            if act["check_name"] == exp["check_name"] and set(act["section_ids"]) == set(exp["section_ids"]):
                found = True
                break
        if not found:
            unmatched_expected.append(exp)

    # Check for extra findings
    extra_findings = []
    for act in findings:
        found = False
        for exp in expected_findings:
            if act["check_name"] == exp["check_name"] and set(act["section_ids"]) == set(exp["section_ids"]):
                found = True
                break
        if not found:
            extra_findings.append(act)

    for exp in unmatched_expected:
        print(f"  MISSING: {exp['check_name']} on sections {exp['section_ids']}")
        passed = False

    for act in extra_findings:
        print(f"  EXTRA: {act['check_name']} on sections {act['section_ids']}")
        passed = False

    # Check quotes are exact substrings of raw_text
    normalized = normalize_text(contract["raw_text"])
    quote_violations = []
    for finding in findings:
        if finding["quote"] not in normalized:
            print(f"  QUOTE MISMATCH: '{finding['quote']}' not found in normalized text")
            passed = False

    return passed


def verify_sample(sample_name, expected_findings):
    """Verify a single sample file."""
    print(f"\n{'='*60}")
    print(f"VERIFYING: {sample_name}.txt")
    print("="*60)

    text = load_file(SAMPLES_DIR / f"{sample_name}.txt")
    files_text = load_file(FILES_DIR / f"{sample_name}.txt")

    # Check that files and samples differ
    if text == files_text:
        print("  WARNING: samples/ and files/ have identical content")
    else:
        print("  INFO: samples/ and files/ have different content")

    result = post_analyze(text)

    if "error" in result:
        print(f"  API ERROR: {result['error']} - {result.get('detail', 'N/A')}")
        return False

    contract = result["contract"]
    findings = result["findings"]

    print(f"\nStatus Code: 200 OK")
    print(f"Findings Count: {len(findings)}")

    if not findings:
        print("  (No findings)")
    else:
        for f in findings:
            print(
                f"  {f['severity']:6} | {f['check_name']:20} | {f['section_ids']} | {f['explanation'][:80]}"
            )

    # Check quote exactness
    normalized = normalize_text(contract["raw_text"])
    quote_violations = []
    for finding in findings:
        if finding["quote"] not in normalized:
            quote_violations.append(finding["quote"])

    if quote_violations:
        print(f"\n  QUOTE VIOLATIONS: {len(quote_violations)}")
        for q in quote_violations[:3]:
            print(f"    '{q[:60]}...'")

    # Compare against expected findings
    passed = check_findings(contract, findings, expected_findings, sample_name)

    # Check raw_text preserves line breaks
    if "\n" not in contract["raw_text"]:
        print(f"  WARNING: raw_text does not preserve line breaks")

    return passed


def main():
    """Main verification function."""
    print("=" * 60)
    print("CONTRACT COMPILER VERIFICATION SCRIPT")
    print("=" * 60)

    # Check backend is running
    try:
        with urllib.request.urlopen(f"{API_URL}/health") as response:
            health = json.loads(response.read().decode("utf-8"))
        print(f"\nBackend Status: {health.get('status', 'unknown')}")
    except Exception as e:
        print(f"\nBackend not running at {API_URL}: {e}")
        sys.exit(1)

    # Load expected findings as dict keyed by filename
    expected_findings = {}
    if EXPECTED_FINDINGS_FILE.exists():
        with open(EXPECTED_FINDINGS_FILE, "r") as f:
            expected_findings = json.load(f)
    else:
        print(f"\nWARNING: Expected findings file not found at {EXPECTED_FINDINGS_FILE}")

    print(f"\nExpected findings loaded: {len(expected_findings)} files")

    # Verify samples
    all_passed = True

    if "clean.txt" in expected_findings:
        clean_passed = verify_sample("clean", expected_findings["clean.txt"])
        if not clean_passed:
            all_passed = False
    else:
        clean_passed = verify_sample("clean", [])
        if not clean_passed:
            all_passed = False

    if "buggy.txt" in expected_findings:
        buggy_passed = verify_sample("buggy", expected_findings["buggy.txt"])
        if not buggy_passed:
            all_passed = False

    # Dump extraction for buggy.txt
    print("\n" + "="*60)
    print("DUMPING EXTRACTION FOR BUGGY.TXT")
    print("="*60)

    text = load_file(SAMPLES_DIR / "buggy.txt")
    result = post_analyze(text)

    if "contract" in result:
        extraction = {
            "sections": result["contract"].get("sections", []),
            "defined_terms": result["contract"].get("defined_terms", []),
            "term_uses": result["contract"].get("term_uses", []),
            "references": result["contract"].get("references", []),
            "obligations": result["contract"].get("obligations", []),
        }
        out_dir = Path(__file__).parent / "out"
        out_dir.mkdir(exist_ok=True)
        with open(out_dir / "buggy_extraction.json", "w") as f:
            json.dump(extraction, f, indent=2)
        print(f"  Extraction dumped to {out_dir}/buggy_extraction.json")
    else:
        print(f"  ERROR: No contract in result")

    # Environment check
    print("\n" + "="*60)
    print("ENVIRONMENT CHECK")
    print("="*60)

    env_file = Path(__file__).parent.parent / "backend" / ".env"
    llm_key_set = False
    llm_model_set = False

    if env_file.exists():
        with open(env_file, "r") as f:
            for line in f:
                if line.startswith("LLM_API_KEY="):
                    llm_key_set = True
                if line.startswith("LLM_MODEL="):
                    llm_model_set = True

    print(f"  LLM_API_KEY set: {'yes' if llm_key_set else 'no'}")
    print(f"  LLM_MODEL set: {'yes' if llm_model_set else 'no'}")

    # Check for real LLM call (not fallback)
    cache_files = list(Path(__file__).parent.parent.glob("backend/extract/.cache/*.json"))
    print(f"  Cache files: {len(cache_files)}")

    # Check .gitignore
    gitignore = Path(__file__).parent.parent / ".gitignore"
    if gitignore.exists():
        with open(gitignore, "r") as f:
            has_env = ".env" in f.read()
        print(f"  .env in .gitignore: {'yes' if has_env else 'no'}")
    else:
        print(f"  .gitignore: missing")

    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)

    if all_passed:
        print("  ALL CHECKS PASSED")
    else:
        print("  SOME CHECKS FAILED")

    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
