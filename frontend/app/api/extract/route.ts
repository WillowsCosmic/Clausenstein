import { NextRequest, NextResponse } from 'next/server';
import { extractFromText } from '@/lib/extract';

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { text } = body;

    if (!text || typeof text !== 'string') {
      return NextResponse.json({ error: 'Text is required' }, { status: 400 });
    }

    const contract = extractFromText(text);

    return NextResponse.json({ contract });
  } catch (error) {
    console.error('Extraction error:', error);
    return NextResponse.json({ error: 'Failed to extract contract' }, { status: 500 });
  }
}