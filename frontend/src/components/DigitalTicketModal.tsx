import React from 'react';
import { Printer, X } from 'lucide-react';
import type { FeeBreakdown, TicketOut } from '../types/parking';
import { buildTicketMatrix, formatCurrency, formatDuration, formatShortDateTime } from '../utils/formatters';

interface DigitalTicketModalProps {
  ticket: TicketOut;
  breakdown?: FeeBreakdown | null;
  onClose: () => void;
}

export const DigitalTicketModal: React.FC<DigitalTicketModalProps> = ({
  ticket,
  breakdown,
  onClose,
}) => {
  const matrix = buildTicketMatrix(ticket.ticket_code);

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="panel-header">
          <div>
            <h3 className="panel-title">StrataPark Digital Pass & Receipt</h3>
            <div className="panel-sub">Synthetic non-PII operational ticket</div>
          </div>
          <button type="button" className="btn btn-sm" onClick={onClose}>
            <X size={15} />
          </button>
        </div>

        <div
          style={{
            background: '#0b101b',
            border: '1px dashed rgba(148,163,184,0.35)',
            borderRadius: 12,
            padding: 16,
            display: 'flex',
            gap: 16,
            alignItems: 'center',
          }}
        >
          <svg
            viewBox="0 0 90 90"
            width={88}
            height={88}
            style={{ background: '#fff', padding: 6, borderRadius: 8, flexShrink: 0 }}
          >
            {matrix.map((row, r) =>
              row.map((on, c) =>
                on ? (
                  <rect key={`${r}-${c}`} x={c * 10} y={r * 10} width={9.2} height={9.2} fill="#0f172a" />
                ) : null,
              ),
            )}
          </svg>

          <div style={{ flex: 1, fontSize: 13 }}>
            <div className="mono" style={{ fontSize: 15, fontWeight: 700, color: '#38bdf8' }}>
              {ticket.ticket_code}
            </div>
            <div style={{ marginTop: 4, color: '#cbd5e1' }}>
              Vehicle Tag: <strong className="mono">{ticket.vehicle_tag}</strong> ({ticket.vehicle_category})
            </div>
            <div style={{ marginTop: 2, color: '#94a3b8' }}>
              Bay Assignment: <strong className="mono">{ticket.slot_code ?? `#${ticket.slot_id}`}</strong>
              {ticket.floor_code ? ` · Floor ${ticket.floor_code}` : ''}
            </div>
            <div style={{ marginTop: 2, color: '#94a3b8' }}>
              Entry: {formatShortDateTime(ticket.entry_time)}
            </div>
            {ticket.exit_time && (
              <div style={{ marginTop: 2, color: '#94a3b8' }}>
                Exit: {formatShortDateTime(ticket.exit_time)} ({formatDuration(ticket.duration_minutes)})
              </div>
            )}
          </div>
        </div>

        {breakdown && (
          <div style={{ marginTop: 14, fontSize: 13, display: 'flex', flexDirection: 'column', gap: 6 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: '#94a3b8' }}>
                Base Parking ({breakdown.billable_hours}h × {formatCurrency(breakdown.hourly_rate)})
              </span>
              <span className="mono">{formatCurrency(breakdown.base_fee)}</span>
            </div>
            {breakdown.surge_fee > 0 && (
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: '#fbbf24' }}>Peak / Occupancy Surge</span>
                <span className="mono">{formatCurrency(breakdown.surge_fee)}</span>
              </div>
            )}
            {breakdown.ev_energy_fee > 0 && (
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: '#38bdf8' }}>EV Energy ({breakdown.ev_kwh_consumed} kWh)</span>
                <span className="mono">{formatCurrency(breakdown.ev_energy_fee)}</span>
              </div>
            )}
            {breakdown.discount_amount > 0 && (
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: '#34d399' }}>Pass Discount</span>
                <span className="mono">-{formatCurrency(breakdown.discount_amount)}</span>
              </div>
            )}
            <div
              style={{
                borderTop: '1px solid rgba(148,163,184,0.2)',
                paddingTop: 8,
                marginTop: 4,
                display: 'flex',
                justifyContent: 'space-between',
                fontWeight: 700,
                fontSize: 16,
              }}
            >
              <span>Total Settled</span>
              <span className="mono" style={{ color: '#34d399' }}>
                {formatCurrency(breakdown.total_fee)}
              </span>
            </div>
          </div>
        )}

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10, marginTop: 18 }}>
          <button type="button" className="btn btn-sm" onClick={() => window.print()}>
            <Printer size={14} />
            Print Ticket
          </button>
          <button type="button" className="btn btn-primary btn-sm" onClick={onClose}>
            Done
          </button>
        </div>
      </div>
    </div>
  );
};
