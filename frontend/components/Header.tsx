'use client';

import SampleSelector from './SampleSelector';

interface HeaderProps {
  contract: any;
  findings: Array<{ severity: string; check_name: string }>;
  selectedSample: string;
  onSampleSelect: (sample: string) => void;
}

export default function Header({ contract, findings, selectedSample, onSampleSelect }: HeaderProps) {
  const highCount = findings.filter((f) => f.severity === 'high').length;
  const mediumCount = findings.filter((f) => f.severity === 'medium').length;
  const lowCount = findings.filter((f) => f.severity === 'low').length;

  return (
    <header className="bg-gray-900 border-b border-gray-700 px-6 py-4 sticky top-0 z-50">
      <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <h1 className="text-3xl font-bold text-gray-100">Contract Compiler</h1>
          <span className="bg-purple-600 text-white text-xs px-3 py-1 rounded-full font-sans">
            Linter, Not Legal Advice
          </span>
        </div>

        {contract && (
          <div className="flex items-center gap-4 bg-gray-800 px-4 py-2 rounded-lg">
            <span className="text-sm text-gray-300">
              {findings.length} issues: {highCount} high, {mediumCount} medium, {lowCount} low
            </span>
          </div>
        )}

        <SampleSelector />
      </div>
    </header>
  );
}