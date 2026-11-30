'use client';

import { useEffect, useState } from 'react';

export default function SampleSelector() {
  const [selected, setSelected] = useState('');

  useEffect(() => {
    // Listen for sample changes from other components
    const handleSampleChange = (e: CustomEvent<string>) => {
      setSelected(e.detail);
    };
    window.addEventListener('sampleChange' as any, handleSampleChange as any);
    return () => window.removeEventListener('sampleChange' as any, handleSampleChange as any);
  }, []);

  return (
    <div className="flex items-center gap-2">
      <label htmlFor="sample-select" className="text-sm text-gray-300">
        Sample:
      </label>
      <select
        id="sample-select"
        value={selected}
        onChange={(e) => {
          const value = e.target.value;
          if (value) {
            setSelected(value);
            window.dispatchEvent(new CustomEvent('sampleChange', { detail: value }));
          }
        }}
        className="bg-gray-800 border border-gray-600 text-gray-100 px-3 py-2 rounded-lg focus:ring-2 focus:ring-purple-500 focus:ring-offset-2 focus:ring-offset-gray-900 outline-none"
      >
        <option value="">Choose a sample...</option>
        <option value="clean">Clean Contract</option>
        <option value="buggy">Buggy Contract</option>
        <option value="real">Real Contract</option>
      </select>
    </div>
  );
}