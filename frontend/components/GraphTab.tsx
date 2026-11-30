'use client';

import { useState } from 'react';

interface GraphTabProps {
  contract: any;
  findings: Array<{ check_name: string; quote: string }>;
  error: string | null;
}

export default function GraphTab({ contract, findings, error }: GraphTabProps) {
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });

  if (!contract) {
    return (
      <div className="flex items-center justify-center h-full text-gray-400">
        Load a contract to see the structure graph
      </div>
    );
  }

  // Calculate positions for nodes
  const nodePositions: Record<string, { x: number; y: number }> = {};
  const nodeWidth = 120;
  const nodeHeight = 50;
  const spacing = 160;
  const startX = 50;
  const startY = 50;

  contract.sections.forEach((section: any, index: number) => {
    nodePositions[section.id] = {
      x: startX + (index % 3) * spacing,
      y: startY + Math.floor(index / 3) * spacing,
    };
  });

  // Find broken references
  const brokenReferences = findings.filter(
    (f) => f.check_name === 'broken_references'
  );
  const brokenTargetIds = new Set<string>();
  brokenReferences.forEach((f) => {
    // Extract target ID from quote like "Section 3"
    const match = f.quote.match(/Section\s+(\d+(?:\.\d+(?:\([a-z]+\))?)?)/);
    if (match) {
      brokenTargetIds.add(match[1]);
    }
  });

  // Handle pan/zoom
  const handleMouseDown = (e: React.MouseEvent) => {
    setIsDragging(true);
    setDragStart({ x: e.clientX - pan.x, y: e.clientY - pan.y });
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (isDragging) {
      setPan({
        x: e.clientX - dragStart.x,
        y: e.clientY - dragStart.y,
      });
    }
  };

  const handleMouseUp = () => {
    setIsDragging(false);
  };

  const handleWheel = (e: React.WheelEvent) => {
    const newZoom = Math.max(0.5, Math.min(3, zoom - e.deltaY * 0.001));
    setZoom(newZoom);
  };

  return (
    <div
      className="relative bg-gray-800/30 rounded-lg overflow-hidden h-full"
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseUp}
      onWheel={handleWheel}
      style={{ cursor: isDragging ? 'grabbing' : 'grab' }}
    >
      <div className="absolute top-2 right-2 bg-gray-900 px-3 py-1 rounded text-xs text-gray-400">
        Scroll to zoom, drag to pan
      </div>

      <svg
        className="w-full h-full min-h-[400px]"
        viewBox="0 0 800 600"
        style={{ transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})` }}
      >
        {/* Edges */}
        {contract.references?.map((ref: any, index: number) => {
          const sourcePos = nodePositions[ref.from_section];
          const targetPos = nodePositions[ref.target_id];

          if (!sourcePos || !targetPos) return null;

          const isBroken = brokenTargetIds.has(ref.target_id);
          const color = isBroken ? '#ef4444' : '#8b5cf6';

          return (
            <g key={index}>
              <line
                x1={sourcePos.x + nodeWidth / 2}
                y1={sourcePos.y + nodeHeight}
                x2={targetPos.x + nodeWidth / 2}
                y2={targetPos.y}
                stroke={color}
                strokeWidth="2"
                strokeDasharray={isBroken ? '5,5' : '0'}
              />
              <circle
                cx={targetPos.x + nodeWidth / 2}
                cy={targetPos.y}
                r="4"
                fill={color}
              />
            </g>
          );
        })}

        {/* Nodes */}
        {contract.sections?.map((section: any, index: number) => {
          const pos = nodePositions[section.id];
          const hasBrokenRef = brokenTargetIds.has(section.id);

          return (
            <g
              key={section.id}
              transform={`translate(${pos.x}, ${pos.y})`}
            >
              <rect
                width={nodeWidth}
                height={nodeHeight}
                rx="8"
                fill="#1f2937"
                stroke={hasBrokenRef ? '#ef4444' : '#4b5563'}
                strokeWidth="2"
              />
              <text
                x={nodeWidth / 2}
                y={nodeHeight / 2 + 5}
                textAnchor="middle"
                fill="#e5e7eb"
                fontSize="14"
                fontFamily="sans-serif"
              >
                Section {section.id}
              </text>
              {hasBrokenRef && (
                <text
                  x={nodeWidth / 2}
                  y={nodeHeight + 25}
                  textAnchor="middle"
                  fill="#ef4444"
                  fontSize="12"
                  fontFamily="sans-serif"
                >
                  MISSING
                </text>
              )}
            </g>
          );
        })}

        {/* Missing reference nodes */}
        {brokenTargetIds.size > 0 && (
          <g transform={`translate(${50 + 3 * spacing}, ${50 + Math.floor((contract.sections?.length || 0) / 3) * spacing + 80})`}>
            <rect width={nodeWidth} height={nodeHeight} rx="8" fill="#1f2937" stroke="#ef4444" strokeWidth="2" />
            <text x={nodeWidth / 2} y={nodeHeight / 2 + 5} textAnchor="middle" fill="#ef4444" fontSize="14" fontFamily="sans-serif">
              MISSING
            </text>
            <text x={nodeWidth / 2} y={nodeHeight + 15} textAnchor="middle" fill="#ef4444" fontSize="10" fontFamily="sans-serif">
              {Array.from(brokenTargetIds).join(', ')}
            </text>
          </g>
        )}
      </svg>
    </div>
  );
}