'use client';

import { useState, useEffect } from 'react';
import SampleSelector from '../components/SampleSelector';
import Header from '../components/Header';
import LeftPane from '../components/LeftPane';
import RightPane from '../components/RightPane';

interface Finding {
  id: string;
  check_name: string;
  severity: 'high' | 'medium' | 'low';
  section_ids: string[];
  quote: string;
  explanation: string;
}

interface Contract {
  raw_text: string;
  sections: Array<{
    id: string;
    title: string | null;
    text: string;
    start: number;
    end: number;
  }>;
  defined_terms: Array<{
    term: string;
    definition: string;
    section_id: string;
    quote: string;
  }>;
  term_uses: Array<{
    term: string;
    section_id: string;
    quote: string;
  }>;
  references: Array<{
    from_section: string;
    target_raw: string;
    target_id: string;
    quote: string;
  }>;
  obligations: Array<{
    kind: string;
    subject: string;
    party: string;
    value: number;
    unit: string;
    section_id: string;
    quote: string;
  }>;
}

export default function Home() {
  const [contract, setContract] = useState<Contract | null>(null);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedFindingId, setSelectedFindingId] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'findings' | 'graph' | 'ask'>('findings');
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState('');
  const [selectedSample, setSelectedSample] = useState('');

  // Handle sample selection
  const handleSampleSelect = async (sample: string) => {
    if (!sample || sample === selectedSample) return;
    
    setSelectedSample(sample);
    setLoading(true);
    setError(null);
    setContract(null);
    setFindings([]);

    try {
      // Fetch sample text from public folder
      const response = await fetch(`/samples/${sample}.txt`);
      if (!response.ok) {
        throw new Error(`Failed to load sample: ${response.statusText}`);
      }
      
      const text = await response.text();

      // Extract structure
      setLoading(true);
      const extractResponse = await fetch('/api/extract', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      });

      if (!extractResponse.ok) {
        const errorData = await extractResponse.json();
        throw new Error(errorData.error || 'Extraction failed');
      }

      const extractData = await extractResponse.json();
      setContract(extractData.contract);

      // Run checks
      const checkResponse = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ contract: extractData.contract }),
      });

      if (!checkResponse.ok) {
        const errorData = await checkResponse.json();
        throw new Error(errorData.error || 'Analysis failed');
      }

      const checkData = await checkResponse.json();
      setFindings(checkData.findings);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  // Listen for sample changes from SampleSelector
  useEffect(() => {
    const handler = (e: any) => {
      handleSampleSelect(e.detail);
    };
    window.addEventListener('sampleChange', handler as any);
    return () => window.removeEventListener('sampleChange', handler as any);
  }, []);

  const handleAsk = async () => {
    if (!question.trim() || !contract || !findings.length) return;

    setLoading(true);
    try {
      const response = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ contract, findings, question }),
      });

      if (!response.ok) {
        throw new Error('Failed to get answer');
      }

      const data = await response.json();
      setAnswer(data.answer);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to get answer');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Header 
        contract={contract} 
        findings={findings} 
        selectedSample={selectedSample}
        onSampleSelect={handleSampleSelect}
      />

      <div className="flex-1 overflow-hidden flex flex-col lg:flex-row gap-4 p-4">
        <LeftPane
          contract={contract}
          findings={findings}
          selectedFindingId={selectedFindingId}
          onSelectFinding={setSelectedFindingId}
          loading={loading}
          error={error}
          onRetry={() => error && handleSampleSelect('buggy')}
        />

        <RightPane
          activeTab={activeTab}
          setActiveTab={setActiveTab}
          contract={contract}
          findings={findings}
          selectedFindingId={selectedFindingId}
          question={question}
          setQuestion={setQuestion}
          answer={answer}
          onAsk={handleAsk}
          loading={loading}
          error={error}
        />
      </div>
    </div>
  );
}