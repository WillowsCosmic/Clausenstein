import { NextRequest, NextResponse } from 'next/server';
import { runAll } from '@/lib/checks';
import type { Contract } from '@/types/contract';

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { contract } = body;

    if (!contract) {
      return NextResponse.json({ error: 'Contract is required' }, { status: 400 });
    }

    const findings = runAll(contract as Contract);

    return NextResponse.json({ findings });
  } catch (error) {
    console.error('Analysis error:', error);
    return NextResponse.json({ error: 'Failed to analyze contract' }, { status: 500 });
  }
}