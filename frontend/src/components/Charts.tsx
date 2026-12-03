import React from 'react';
import type { FloorOccupancySlice, ForecastPoint, HourlyMetricPoint } from '../types/parking';
import { formatCurrency } from '../utils/formatters';

interface OccupancyTrendChartProps {
  trend: HourlyMetricPoint[];
  forecast: ForecastPoint[];
  totalSlots: number;
}

export const OccupancyTrendChart: React.FC<OccupancyTrendChartProps> = ({
  trend,
  forecast,
  totalSlots,
}) => {
  const width = 640;
  const height = 220;
  const padL = 38;
  const padR = 16;
  const padT = 16;
  const padB = 30;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const actualPoints = trend.map((pt) => ({
    label: pt.hour_label,
    pct: totalSlots > 0 ? Math.min(100, (pt.occupied / totalSlots) * 100) : 0,
  }));
  const forecastPoints = forecast.map((fp) => ({
    label: fp.hour_label,
    pct: fp.predicted_occupancy_pct,
    low: fp.confidence_low_pct,
    high: fp.confidence_high_pct,
  }));

  const totalCount = Math.max(1, actualPoints.length + forecastPoints.length - 1);
  const xAt = (idx: number) => padL + (idx / totalCount) * plotW;
  const yAt = (pct: number) => padT + plotH - (pct / 100) * plotH;

  const actualPath = actualPoints
    .map((p, i) => `${i === 0 ? 'M' : 'L'} ${xAt(i).toFixed(1)} ${yAt(p.pct).toFixed(1)}`)
    .join(' ');

  const actualArea =
    actualPoints.length > 0
      ? `${actualPath} L ${xAt(actualPoints.length - 1).toFixed(1)} ${(padT + plotH).toFixed(1)} L ${xAt(0).toFixed(1)} ${(padT + plotH).toFixed(1)} Z`
      : '';

  const forecastStartIdx = Math.max(0, actualPoints.length - 1);
  const combinedForecast =
    actualPoints.length > 0
      ? [{ label: actualPoints[actualPoints.length - 1].label, pct: actualPoints[actualPoints.length - 1].pct }, ...forecastPoints]
      : forecastPoints;

  const forecastPath = combinedForecast
    .map((p, i) => `${i === 0 ? 'M' : 'L'} ${xAt(forecastStartIdx + i).toFixed(1)} ${yAt(p.pct).toFixed(1)}`)
    .join(' ');

  return (
    <svg viewBox={`0 0 ${width} ${height}`} style={{ width: '100%', height: 'auto', display: 'block' }}>
      <defs>
        <linearGradient id="occGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.35" />
          <stop offset="100%" stopColor="#38bdf8" stopOpacity="0.02" />
        </linearGradient>
      </defs>

      {[0, 25, 50, 75, 100].map((tick) => {
        const y = yAt(tick);
        return (
          <g key={tick}>
            <line
              x1={padL}
              y1={y}
              x2={width - padR}
              y2={y}
              stroke="rgba(148,163,184,0.14)"
              strokeDasharray={tick === 80 ? '4 4' : undefined}
            />
            <text x={padL - 6} y={y + 4} textAnchor="end" fill="#64748b" fontSize="10" fontFamily="monospace">
              {tick}%
            </text>
          </g>
        );
      })}

      {/* 80% surge threshold marker */}
      <line
        x1={padL}
        y1={yAt(80)}
        x2={width - padR}
        y2={yAt(80)}
        stroke="rgba(245,158,11,0.45)"
        strokeDasharray="5 4"
      />

      {actualArea && <path d={actualArea} fill="url(#occGrad)" />}
      {actualPath && <path d={actualPath} fill="none" stroke="#38bdf8" strokeWidth="2.4" />}
      {forecastPath && (
        <path d={forecastPath} fill="none" stroke="#a78bfa" strokeWidth="2.2" strokeDasharray="5 4" />
      )}

      {actualPoints.map((p, i) =>
        i % 4 === 0 ? (
          <text
            key={`ax-${p.label}-${i}`}
            x={xAt(i)}
            y={height - 8}
            textAnchor="middle"
            fill="#64748b"
            fontSize="10"
            fontFamily="monospace"
          >
            {p.label}
          </text>
        ) : null,
      )}

      {forecastPoints.map((p, i) =>
        i % 2 === 1 ? (
          <text
            key={`fx-${p.label}-${i}`}
            x={xAt(actualPoints.length + i)}
            y={height - 8}
            textAnchor="middle"
            fill="#a78bfa"
            fontSize="10"
            fontFamily="monospace"
          >
            {p.label}
          </text>
        ) : null,
      )}
    </svg>
  );
};

interface FloorStackBarsProps {
  floors: FloorOccupancySlice[];
  onSelectFloor?: (floorId: number) => void;
}

export const FloorStackBars: React.FC<FloorStackBarsProps> = ({ floors, onSelectFloor }) => {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 11 }}>
      {floors.map((f) => {
        const total = Math.max(1, f.total);
        const occW = (f.occupied / total) * 100;
        const resW = (f.reserved / total) * 100;
        const maintW = (f.maintenance / total) * 100;
        return (
          <div
            key={f.floor_id}
            onClick={() => onSelectFloor?.(f.floor_id)}
            style={{ cursor: onSelectFloor ? 'pointer' : 'default' }}
          >
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                fontSize: 12.5,
                marginBottom: 4,
              }}
            >
              <span>
                <strong className="mono" style={{ color: '#38bdf8', marginRight: 8 }}>
                  {f.floor_code}
                </strong>
                <span style={{ color: '#cbd5e1' }}>{f.floor_name}</span>
              </span>
              <span className="mono" style={{ fontSize: 12, color: '#94a3b8' }}>
                {f.occupied}/{f.total} occ · {f.available} free ({f.occupancy_pct}%)
              </span>
            </div>
            <div
              style={{
                height: 10,
                borderRadius: 99,
                background: 'rgba(16, 185, 129, 0.16)',
                overflow: 'hidden',
                display: 'flex',
              }}
            >
              <div style={{ width: `${occW}%`, background: '#38bdf8' }} title={`Occupied: ${f.occupied}`} />
              <div style={{ width: `${resW}%`, background: '#a78bfa' }} title={`Reserved: ${f.reserved}`} />
              <div style={{ width: `${maintW}%`, background: '#f59e0b' }} title={`Maint/Fault: ${f.maintenance}`} />
            </div>
          </div>
        );
      })}
    </div>
  );
};

interface RevenueBarChartProps {
  data: Record<string, number>;
}

export const RevenueBarChart: React.FC<RevenueBarChartProps> = ({ data }) => {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1]);
  const maxVal = Math.max(1, ...entries.map(([, v]) => v));

  if (entries.length === 0) {
    return <div style={{ color: '#64748b', fontSize: 13 }}>No completed checkout revenue recorded yet.</div>;
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      {entries.map(([category, amount]) => {
        const pct = (amount / maxVal) * 100;
        return (
          <div key={category}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12.5, marginBottom: 4 }}>
              <span className="mono" style={{ fontWeight: 600 }}>{category}</span>
              <span className="mono" style={{ color: '#34d399' }}>{formatCurrency(amount)}</span>
            </div>
            <div style={{ height: 8, background: 'rgba(148,163,184,0.12)', borderRadius: 99, overflow: 'hidden' }}>
              <div
                style={{
                  width: `${pct}%`,
                  height: '100%',
                  background: 'linear-gradient(90deg, #10b981, #38bdf8)',
                  borderRadius: 99,
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
};
