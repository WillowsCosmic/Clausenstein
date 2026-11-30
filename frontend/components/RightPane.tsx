'use client';

import { useState } from 'react';
import FindingsTab from './FindingsTab';
import GraphTab from './GraphTab';
import AskTab from './AskTab';

interface RightPaneProps {
  activeTab: 'findings' | 'graph' | 'ask';
  setActiveTab: (tab: 'findings' | 'graph' | 'ask') => void;
  contract: any;
  findings: Array<{ id: string; check_name: string; severity: string; section_ids: string[]; quote: string; explanation: string }>;
  selectedFindingId: string | null;
  question: string;
  setQuestion: (question: string) => void;
  answer: string;
  onAsk: () => void;
  loading: boolean;
  error: string | null;
}

export default function RightPane({
  activeTab,
  setActiveTab,
  contract,
  findings,
  selectedFindingId,
  question,
  setQuestion,
  answer,
  onAsk,
  loading,
  error,
}: RightPaneProps) {
  const [showAskInput, setShowAskInput] = useState(false);

  const severityCounts = {
    high: findings.filter((f) => f.severity === 'high').length,
    medium: findings.filter((f) => f.severity === 'medium').length,
    low: findings.filter((f) => f.severity === 'low').length,
  };

  return (
    <div className="flex-1 flex flex-col bg-gray-900 rounded-lg overflow-hidden">
      {/* Tab navigation */}
      <div className="flex border-b border-gray-700">
        <button
          onClick={() => setActiveTab('findings')}
          className={`px-6 py-3 font-semibold text-sm transition-colors focus-ring ${
            activeTab === 'findings'
              ? 'text-purple-400 border-b-2 border-purple-500'
              : 'text-gray-400 hover:text-gray-300'
          }`}
        >
          Findings ({findings.length})
          {severityCounts.high > 0 && (
            <span className="ml-2 bg-red-500 text-white text-xs px-2 py-0.5 rounded-full">
              {severityCounts.high}
            </span>
          )}
        </button>
        <button
          onClick={() => setActiveTab('graph')}
          className={`px-6 py-3 font-semibold text-sm transition-colors focus-ring ${
            activeTab === 'graph'
              ? 'text-purple-400 border-b-2 border-purple-500'
              : 'text-gray-400 hover:text-gray-300'
          }`}
        >
          Graph
        </button>
        <button
          onClick={() => setActiveTab('ask')}
          className={`px-6 py-3 font-semibold text-sm transition-colors focus-ring ${
            activeTab === 'ask'
              ? 'text-purple-400 border-b-2 border-purple-500'
              : 'text-gray-400 hover:text-gray-300'
          }`}
        >
          Ask
        </button>
      </div>

      {/* Tab content */}
      <div className="flex-1 overflow-auto p-6">
        {error ? (
          <div className="text-red-500">{error}</div>
        ) : (
          <>
            {activeTab === 'findings' && (
              <FindingsTab
                findings={findings}
                selectedFindingId={selectedFindingId}
                onSelectFinding={() => {}}
                contract={contract}
              />
            )}

            {activeTab === 'graph' && (
              <GraphTab
                contract={contract}
                findings={findings}
                error={error}
              />
            )}

            {activeTab === 'ask' && (
              <AskTab
                question={question}
                setQuestion={setQuestion}
                answer={answer}
                onAsk={onAsk}
                loading={loading}
              />
            )}
          </>
        )}
      </div>
    </div>
  );
}