/** Dynamic responsive SVG Systolic Blood Pressure trend chart for Mother & Doctor views. */

import type { CheckupRecord } from '../types/portal';

export interface BpTrajectoryChartProps {
  visits: CheckupRecord[];
}

export function BpTrajectoryChart({ visits }: BpTrajectoryChartProps) {
  if (visits.length === 0) {
    return (
      <div className="aanchal-empty-state" role="status">
        <p>No antenatal checkup vitals recorded yet for trajectory plotting.</p>
      </div>
    );
  }

  const ordered = [...visits].slice(-6);
  const width = 460;
  const minBp = 85;
  const maxBp = 175;
  const yFor = (sbp: number) => {
    const clamped = Math.max(minBp, Math.min(maxBp, sbp));
    return 90 - ((clamped - minBp) / (maxBp - minBp)) * 75;
  };
  const stepX = ordered.length > 1 ? 350 / (ordered.length - 1) : 0;
  const pts = ordered.map((v, i) => ({
    x: ordered.length === 1 ? 230 : Math.round(55 + i * stepX),
    y: Math.round(yFor(v.systolicBp)),
    v,
  }));
  const polyPoints = pts.map((p) => `${p.x},${p.y}`).join(' ');
  const y140 = Math.round(yFor(140));
  const y120 = Math.round(yFor(120));

  return (
    <div className="aanchal-chart-box">
      <span className="aanchal-label-inline">Systolic BP Trajectory (mmHg)</span>
      <svg
        viewBox={`0 0 ${width} 115`}
        className="aanchal-chart-svg"
        role="img"
        aria-label="Longitudinal Systolic Blood Pressure trend chart"
      >
        <line x1="34" y1={y140} x2="438" y2={y140} stroke="#FECACA" strokeWidth="1.2" strokeDasharray="4 3" />
        <text x="4" y={y140 + 4} fill="#991B1B" fontSize="10" fontFamily="monospace">
          140
        </text>
        <line x1="34" y1={y120} x2="438" y2={y120} stroke="#E2E8F0" strokeWidth="1" />
        <text x="4" y={y120 + 4} fill="#3F4947" fontSize="10" fontFamily="monospace">
          120
        </text>
        {pts.length >= 2 && (
          <polyline fill="none" stroke="#00514D" strokeWidth="2.5" points={polyPoints} />
        )}
        {pts.map((p) => (
          <g key={p.v.id}>
            <circle
              cx={p.x}
              cy={p.y}
              r={p.v.systolicBp >= 140 ? 5 : 4}
              fill={p.v.systolicBp >= 140 ? '#B91C1C' : '#00514D'}
            />
            <text x={p.x - 16} y="108" fill="#3F4947" fontSize="10">
              W{Math.round(p.v.gestationalWeeks)}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}
