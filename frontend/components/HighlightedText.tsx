'use client';

import { useMemo } from 'react';

interface HighlightedTextProps {
  text: string;
  findings: Array<{ id: string; quote: string; severity: string; section_ids: string[] }>;
  selectedFindingId: string | null;
  onSelectFinding: (id: string | null) => void;
}

export default function HighlightedText({
  text,
  findings,
  selectedFindingId,
  onSelectFinding,
}: HighlightedTextProps) {
  // Group findings by quote for overlapping highlights
  const highlights = useMemo(() => {
    const quoteHighlights: Record<string, typeof findings> = {};
    findings.forEach((finding) => {
      if (!quoteHighlights[finding.quote]) {
        quoteHighlights[finding.quote] = [];
      }
      quoteHighlights[finding.quote].push(finding);
    });
    return quoteHighlights;
  }, [findings]);

  // Calculate severity for a position
  const getSeverityForPosition = (start: number, end: number): 'high' | 'medium' | 'low' | null => {
    let maxSeverity: 'high' | 'medium' | 'low' | null = null;
    let maxSeverityOrder = 3;

    const severityOrder: Record<string, number> = { high: 0, medium: 1, low: 2 };

    findings.forEach((finding) => {
      // Find start of quote in text
      const quoteStart = text.indexOf(finding.quote);
      if (quoteStart !== -1) {
        const quoteEnd = quoteStart + finding.quote.length;
        // Check if this highlight overlaps with the given range
        if (start < quoteEnd && end > quoteStart) {
          const severity = finding.severity;
          if (severityOrder[severity] < maxSeverityOrder) {
            maxSeverity = severity as 'high' | 'medium' | 'low';
            maxSeverityOrder = severityOrder[severity];
          }
        }
      }
    });

    return maxSeverity;
  };

  // Find all highlight ranges and their severities
  const highlightRanges = useMemo(() => {
    const ranges: Array<{ start: number; end: number; severities: string[] }> = [];
    Object.entries(highlights).forEach(([quote, quoteFindings]) => {
      let searchStart = 0;
      while (true) {
        const index = text.indexOf(quote, searchStart);
        if (index === -1) break;

        const end = index + quote.length;
        const severities = quoteFindings.map((f) => f.severity);

        ranges.push({ start: index, end, severities });

        searchStart = end;
      }
    });

    // Sort by start position
    return ranges.sort((a, b) => a.start - b.start);
  }, [text, highlights]);

  // Split text into spans with highlighting
  const textSpans = useMemo(() => {
    const spans: Array<{ text: string; severity: string | null; findingId: string | null }> = [];
    let currentIndex = 0;

    highlightRanges.forEach((range, index) => {
      // Add text before this highlight
      if (range.start > currentIndex) {
        spans.push({ text: text.substring(currentIndex, range.start), severity: null, findingId: null });
      }

      // Find the highest severity for this highlight
      const severities = range.severities;
      const severity = severities.includes('high')
        ? 'high'
        : severities.includes('medium')
        ? 'medium'
        : 'low';

      // Find the finding ID (for first finding with this severity)
      let findingId: string | null = null;
      Object.entries(highlights).forEach(([quote, quoteFindings]) => {
        if (quoteFindings.some((f) => f.severity === severity)) {
          findingId = quoteFindings[0].id;
        }
      });

      spans.push({ text: range.start === range.end ? '' : text.substring(range.start, range.end), severity, findingId });

      currentIndex = range.end;
    });

    // Add remaining text
    if (currentIndex < text.length) {
      spans.push({ text: text.substring(currentIndex), severity: null, findingId: null });
    }

    return spans;
  }, [text, highlightRanges, highlights]);

  return (
    <div className="whitespace-pre-wrap font-serif">
      {textSpans.map((span, index) => {
        if (span.severity) {
          const isHighlighting = span.findingId === selectedFindingId;

          let bgClass = 'bg-transparent';
          if (span.severity === 'high') bgClass = 'bg-red-900/30';
          else if (span.severity === 'medium') bgClass = 'bg-amber-900/30';
          else if (span.severity === 'low') bgClass = 'bg-gray-800/30';

          if (isHighlighting) bgClass = 'bg-purple-600/50 glow-highlight';

          return (
            <span
              key={index}
              className={`${bgClass} cursor-pointer rounded px-1 transition-colors`}
              onClick={() => onSelectFinding(span.findingId)}
              title={
                span.findingId
                  ? `Click to view finding details`
                  : undefined
              }
            >
              {span.text}
            </span>
          );
        }

        return <span key={index}>{span.text}</span>;
      })}
    </div>
  );
}