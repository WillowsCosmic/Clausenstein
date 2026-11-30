'use client';

interface FindingsTabProps {
  findings: Array<{ id: string; check_name: string; severity: string; section_ids: string[]; quote: string; explanation: string }>;
  selectedFindingId: string | null;
  onSelectFinding: (id: string | null) => void;
  contract: any;
}

export default function FindingsTab({
  findings,
  selectedFindingId,
  onSelectFinding,
  contract,
}: FindingsTabProps) {
  const severityColors: Record<string, string> = {
    high: 'text-red-500 bg-red-900/20 border-red-500/30',
    medium: 'text-amber-500 bg-amber-900/20 border-amber-500/30',
    low: 'text-gray-400 bg-gray-800/30 border-gray-600/30',
  };

  const groupedFindings = findings.reduce(
    (acc, finding) => {
      if (!acc[finding.severity]) acc[finding.severity] = [];
      acc[finding.severity].push(finding);
      return acc;
    },
    {} as Record<string, typeof findings>
  );

  const severityOrder: string[] = ['high', 'medium', 'low'];

  return (
    <div className="space-y-6">
      {severityOrder.map((severity) => {
        const severityFindings = groupedFindings[severity] || [];
        if (severityFindings.length === 0) return null;

        return (
          <div key={severity}>
            <h3 className={`text-lg font-bold mb-3 ${severityColors[severity]}`}>
              {severity.charAt(0).toUpperCase() + severity.slice(1)} Severity
              <span className="ml-2 bg-gray-700 text-white text-sm px-2 py-0.5 rounded-full">
                {severityFindings.length}
              </span>
            </h3>
            <div className="grid gap-4">
              {severityFindings.map((finding) => (
                <div
                  key={finding.id}
                  onClick={() => onSelectFinding(finding.id)}
                  className={`p-4 rounded-lg border-2 cursor-pointer transition-all ${
                    selectedFindingId === finding.id
                      ? 'border-purple-500 bg-purple-900/20'
                      : 'border-gray-700 hover:border-gray-600 bg-gray-800/30'
                  }`}
                >
                  <div className="flex items-center gap-2 mb-2">
                    <span className={`text-xs font-bold px-2 py-1 rounded ${severityColors[severity]}`}>
                      {finding.severity.toUpperCase()}
                    </span>
                    <span className="text-sm text-purple-400 font-mono">{finding.check_name}</span>
                    <span className="text-xs text-gray-500">
                      Sections: {finding.section_ids.join(', ')}
                    </span>
                  </div>
                  <p className="text-gray-200 mb-2 text-sm">{finding.explanation}</p>
                  <div className="bg-gray-900/50 p-2 rounded text-xs text-gray-400 font-mono overflow-x-auto">
                    "{finding.quote}"
                  </div>
                </div>
              ))}
            </div>
          </div>
        );
      })}

      {findings.length === 0 && (
        <div className="text-center py-12">
          <p className="text-gray-400 text-lg">No issues found!</p>
          <p className="text-gray-500 text-sm mt-2">
            This contract passed all validation checks.
          </p>
        </div>
      )}
    </div>
  );
}