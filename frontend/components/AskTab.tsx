'use client';

interface AskTabProps {
  question: string;
  setQuestion: (question: string) => void;
  answer: string;
  onAsk: () => void;
  loading: boolean;
}

export default function AskTab({
  question,
  setQuestion,
  answer,
  onAsk,
  loading,
}: AskTabProps) {
  return (
    <div className="space-y-6">
      <div>
        <label htmlFor="question-input" className="block text-sm font-medium text-gray-300 mb-2">
          Ask about this contract
        </label>
        <div className="flex gap-2">
          <input
            id="question-input"
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                onAsk();
              }
            }}
            placeholder="e.g., What are the findings?"
            className="flex-1 bg-gray-800 border border-gray-600 text-gray-100 px-4 py-2 rounded-lg focus-ring focus:ring-2 focus:ring-purple-500 outline-none"
            disabled={loading}
          />
          <button
            onClick={onAsk}
            disabled={loading || !question.trim()}
            className="bg-purple-600 hover:bg-purple-700 disabled:bg-gray-700 disabled:cursor-not-allowed text-white px-6 py-2 rounded-lg transition-colors focus-ring"
          >
            {loading ? (
              <span className="flex items-center gap-2">
                <span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                Analyzing
              </span>
            ) : (
              'Ask'
            )}
          </button>
        </div>
      </div>

      {answer && (
        <div className="bg-gray-800/50 rounded-lg p-6 border border-gray-700">
          <h3 className="font-bold text-purple-400 mb-2">Answer</h3>
          <p className="text-gray-200 whitespace-pre-wrap">{answer}</p>
        </div>
      )}

      {!answer && !loading && (
        <div className="text-center py-12">
          <p className="text-gray-400 text-lg">Ask a question about the contract</p>
          <p className="text-gray-500 text-sm mt-2">
            Get answers based on the contract analysis
          </p>
        </div>
      )}
    </div>
  );
}