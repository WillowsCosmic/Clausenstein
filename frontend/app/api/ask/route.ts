import { NextRequest, NextResponse } from 'next/server';

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { contract, findings, question } = body;

    if (!contract || !findings || !question) {
      return NextResponse.json(
        { error: 'Contract, findings, and question are required' },
        { status: 400 }
      );
    }

    // Count findings by severity
    const highCount = (findings as Array<{ severity: string }>).filter(
      (f) => f.severity === 'high'
    ).length;
    const mediumCount = (findings as Array<{ severity: string }>).filter(
      (f) => f.severity === 'medium'
    ).length;
    const lowCount = (findings as Array<{ severity: string }>).filter(
      (f) => f.severity === 'low'
    ).length;

    const questionLower = question.toLowerCase();

    let answer = '';

    if (questionLower.includes('findings') || questionLower.includes('issues')) {
      if (findings.length > 0) {
        answer = `The contract analysis found ${findings.length} issues: ${highCount} high severity, ${mediumCount} medium severity, and ${lowCount} low severity.`;
      } else {
        answer = 'No issues were found in the contract analysis.';
      }
    } else if (questionLower.includes('severity')) {
      answer = `Summary of findings: ${highCount} high, ${mediumCount} medium, ${lowCount} low severity issues.`;
    } else if (questionLower.includes('undefined')) {
      const undefinedFindings = (findings as Array<{ check_name: string; explanation: string }>).filter(
        (f) => f.check_name === 'undefined_terms'
      );
      if (undefinedFindings.length > 0) {
        const terms = undefinedFindings.map((f) => f.explanation).join(' ');
        answer = `Undefined terms found: ${terms}`;
      } else {
        answer = 'No undefined terms found in the contract.';
      }
    } else if (questionLower.includes('conflict') || questionLower.includes('conflicting')) {
      const conflictFindings = (findings as Array<{ check_name: string }>).filter(
        (f) => f.check_name === 'conflicting_values'
      );
      if (conflictFindings.length > 0) {
        answer = `Found ${conflictFindings.length} conflicting value issues.`;
      } else {
        answer = 'No conflicting values found in the contract.';
      }
    } else if (questionLower.includes('dead') || questionLower.includes('termination')) {
      const deadFindings = (findings as Array<{ check_name: string }>).filter(
        (f) => f.check_name === 'dead_termination'
      );
      if (deadFindings.length > 0) {
        answer = 'Found termination rights that may be unworkable due to term length constraints.';
      } else {
        answer = 'No termination rights issues found.';
      }
    } else if (questionLower.includes('unused')) {
      const unusedFindings = (findings as Array<{ check_name: string }>).filter(
        (f) => f.check_name === 'unused_terms'
      );
      if (unusedFindings.length > 0) {
        answer = `Found ${unusedFindings.length} unused defined terms.`;
      } else {
        answer = 'No unused defined terms found.';
      }
    } else if (questionLower.includes('reference') || questionLower.includes('broken')) {
      const refFindings = (findings as Array<{ check_name: string }>).filter(
        (f) => f.check_name === 'broken_references'
      );
      if (refFindings.length > 0) {
        answer = `Found ${refFindings.length} broken section references.`;
      } else {
        answer = 'All section references are valid.';
      }
    } else if (questionLower.includes('summary')) {
      answer = `Contract has ${contract.sections?.length || 0} sections and ${contract.defined_terms?.length || 0} defined terms. Analysis found ${findings.length} issues overall.`;
    } else {
      answer = `I analyzed the contract and found ${findings.length} issues. For more details, review the findings by severity: ${highCount} high, ${mediumCount} medium, ${lowCount} low.`;
    }

    return NextResponse.json({ answer });
  } catch (error) {
    console.error('Ask error:', error);
    return NextResponse.json({ error: 'Failed to answer question' }, { status: 500 });
  }
}