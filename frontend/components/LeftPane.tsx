'use client';

import { useEffect, useRef } from 'react';
import HighlightedText from '../components/HighlightedText';

interface LeftPaneProps {
  contract: any;
  findings: Array<{ id: string; quote: string; severity: string; section_ids: string[] }>;
  selectedFindingId: string | null;
  onSelectFinding: (id: string | null) => void;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

export default function LeftPane({
  contract,
  findings,
  selectedFindingId,
  onSelectFinding,
  loading,
  error,
  onRetry,
}: LeftPaneProps) {
  const contractRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (selectedFindingId && contractRef.current) {
      const finding = findings.find((f) => f.id === selectedFindingId);
      if (finding) {
        // Find the quote in text and scroll to it
        const quote = finding.quote;
        const textNode = contractRef.current;
        if (textNode && quote) {
          const range = document.createRange();
          const walker = document.createTreeWalker(textNode, NodeFilter.SHOW_TEXT, null);

          let node: Node | null;
          while ((node = walker.nextNode())) {
            const text = node.textContent || '';
            const index = text.indexOf(quote);
            if (index !== -1) {
              range.selectNodeContents(node);
              range.setStart(node, index);
              range.setEnd(node, index + quote.length);

              const selection = window.getSelection();
              if (selection) {
                selection.removeAllRanges();
                selection.addRange(range);
                const rect = range.getBoundingClientRect();
                window.scrollTo({ top: rect.top - 100, behavior: 'smooth' });

                // Flash highlight
                setTimeout(() => {
                  selection.removeAllRanges();
                }, 1500);
              }
              break;
            }
          }
        }
      }
    }
  }, [selectedFindingId, findings]);

  if (loading) {
    return (
      <div className="flex-1 bg-gray-900 rounded-lg p-6 flex flex-col items-center justify-center gap-4">
        <div className="w-12 h-12 border-4 border-purple-600 border-t-transparent rounded-full animate-spin" />
        <p className="text-gray-400">Extracting structure...</p>
        <p className="text-gray-500">Running checks...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex-1 bg-red-900/10 border border-red-500 rounded-lg p-6">
        <h3 className="text-red-500 font-bold mb-2">Error</h3>
        <p className="text-gray-300 mb-4">{error}</p>
        <button
          onClick={onRetry}
          className="bg-red-600 hover:bg-red-700 text-white px-4 py-2 rounded-lg focus-ring transition-colors"
        >
          Retry
        </button>
      </div>
    );
  }

  if (!contract) {
    return (
      <div className="flex-1 bg-gray-900 rounded-lg p-6 flex flex-col items-center justify-center">
        <p className="text-gray-400 text-center">
          Select a sample contract or upload a file to begin analysis.
        </p>
        <p className="text-gray-500 text-sm mt-2">
          Upload .txt or .pdf files up to 200 KB
        </p>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col gap-4">
      <div className="flex-1 bg-gray-900 rounded-lg p-6 overflow-auto">
        <h2 className="text-lg font-bold mb-4 text-purple-400">Contract Text</h2>
        <div ref={contractRef} className="prose prose-invert max-w-none">
          <HighlightedText
            text={contract.raw_text}
            findings={findings}
            selectedFindingId={selectedFindingId}
            onSelectFinding={onSelectFinding}
          />
        </div>
      </div>

      <div className="bg-gray-800 rounded-lg p-4">
        <h3 className="font-bold mb-2 text-gray-200">Upload Contract</h3>
        <div className="border-2 border-dashed border-gray-600 rounded-lg p-8 text-center hover:border-purple-500 transition-colors">
          <p className="text-gray-400">Drag & drop or click to upload</p>
          <p className="text-gray-500 text-sm mt-1">.txt, .pdf (max 200 KB)</p>
        </div>
      </div>
    </div>
  );
}