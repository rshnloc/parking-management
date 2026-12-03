import React, { useState } from 'react';
import { ArrowRight, Calculator, CheckCircle2, LogIn, LogOut, Sparkles, Ticket } from 'lucide-react';
import { api } from '../api/client';
import { DigitalTicketModal } from '../components/DigitalTicketModal';
import type {
  CheckoutQuoteOut,
  FeeBreakdown,
  FloorSummaryOut,
  GateOut,
  SlotRecommendation,
  TicketOut,
  VehicleCategory,
} from '../types/parking';
import { formatCurrency, formatDuration, formatTimeAgo } from '../utils/formatters';

interface GateKioskViewProps {
  floors: FloorSummaryOut[];
  gates: GateOut[];
  activeTickets: TicketOut[];
  onCompleted: (message: string) => void;
  onError: (message: string) => void;
}

export const GateKioskView: React.FC<GateKioskViewProps> = ({
  floors,
  gates,
  activeTickets,
  onCompleted,
  onError,
}) => {
  // Check-In State
  const [vehicleTag, setVehicleTag] = useState(`TAG-${Math.floor(4000 + Math.random() * 5000)}`);
  const [vehicleCategory, setVehicleCategory] = useState<VehicleCategory>('SEDAN');
  const [entryGateCode, setEntryGateCode] = useState('GATE-IN-N');
  const [preferredFloorId, setPreferredFloorId] = useState<string>('');
  const [preferElevator, setPreferElevator] = useState(true);
  const [preferExit, setPreferExit] = useState(false);
  const [needsEv, setNeedsEv] = useState(false);
  const [needsCovered, setNeedsCovered] = useState(false);
  const [startEvCharge, setStartEvCharge] = useState(false);
  const [passCode, setPassCode] = useState('');
  const [recommendations, setRecommendations] = useState<SlotRecommendation[]>([]);
  const [selectedRecSlotId, setSelectedRecSlotId] = useState<number | null>(null);
  const [busyIn, setBusyIn] = useState(false);

  // Checkout State
  const [ticketQuery, setTicketQuery] = useState('');
  const [selectedTicketCode, setSelectedTicketCode] = useState('');
  const [exitGateCode, setExitGateCode] = useState('GATE-OUT-E');
  const [paymentMethod, setPaymentMethod] = useState('CARD_TERMINAL');
  const [lostTicket, setLostTicket] = useState(false);
  const [quote, setQuote] = useState<CheckoutQuoteOut | null>(null);
  const [busyOut, setBusyOut] = useState(false);

  // Modal receipt
  const [modalTicket, setModalTicket] = useState<{
    ticket: TicketOut;
    breakdown?: FeeBreakdown | null;
  } | null>(null);

  const entryGates = gates.filter((g) => g.direction === 'ENTRY' || g.direction === 'BI_DIRECTIONAL');
  const exitGates = gates.filter((g) => g.direction === 'EXIT' || g.direction === 'BI_DIRECTIONAL');

  const handlePreviewAllocation = async () => {
    setBusyIn(true);
    try {
      const recs = await api.recommendSlots(
        {
          vehicle_category: vehicleCategory,
          preferred_floor_id: preferredFloorId ? Number(preferredFloorId) : null,
          prefer_near_elevator: preferElevator,
          prefer_near_exit: preferExit,
          needs_ev_charger: needsEv,
          needs_covered: needsCovered,
        },
        5,
      );
      setRecommendations(recs);
      setSelectedRecSlotId(recs[0]?.slot_id ?? null);
      if (recs.length === 0) onError('No compatible bays found for selected criteria');
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Allocation preview failed');
    } finally {
      setBusyIn(false);
    }
  };

  const handleCheckIn = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusyIn(true);
    try {
      const res = await api.checkInVehicle({
        vehicle_tag: vehicleTag,
        vehicle_category: vehicleCategory,
        entry_gate_code: entryGateCode,
        preferred_floor_id: preferredFloorId ? Number(preferredFloorId) : null,
        slot_id: selectedRecSlotId,
        prefer_near_elevator: preferElevator,
        prefer_near_exit: preferExit,
        needs_ev_charger: needsEv,
        needs_covered: needsCovered,
        start_ev_charging: startEvCharge,
        pass_code: passCode.trim() || null,
      });
      setModalTicket({ ticket: res.ticket });
      setRecommendations([]);
      setSelectedRecSlotId(null);
      setVehicleTag(`TAG-${Math.floor(4000 + Math.random() * 5000)}`);
      onCompleted(`Admitted ${res.ticket.vehicle_tag} -> ${res.recommendation.slot_code}`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Vehicle check-in failed');
    } finally {
      setBusyIn(false);
    }
  };

  const handleGetQuote = async (code: string, isLost = lostTicket) => {
    if (!code) return;
    setBusyOut(true);
    try {
      const q = await api.getCheckoutQuote(code, isLost);
      setQuote(q);
      setSelectedTicketCode(code);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Quote calculation failed');
    } finally {
      setBusyOut(false);
    }
  };

  const handleCheckout = async () => {
    if (!selectedTicketCode) return;
    setBusyOut(true);
    try {
      const settled = await api.checkoutVehicle(selectedTicketCode, {
        exit_gate_code: exitGateCode,
        payment_method: paymentMethod,
        lost_ticket: lostTicket,
      });
      setModalTicket({ ticket: settled.ticket, breakdown: settled.breakdown });
      setQuote(null);
      setSelectedTicketCode('');
      onCompleted(`Settled ${settled.ticket.ticket_code} (${formatCurrency(settled.breakdown.total_fee)})`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Checkout failed');
    } finally {
      setBusyOut(false);
    }
  };

  const filteredTickets = activeTickets.filter((t) => {
    const q = ticketQuery.trim().toUpperCase();
    if (!q) return true;
    return t.ticket_code.toUpperCase().includes(q) || t.vehicle_tag.toUpperCase().includes(q);
  });

  return (
    <div className="grid-2">
      {/* Entry Gate Check-In */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">
              <LogIn size={17} color="#10b981" />
              Entry Gate & Smart Slot Allocation
            </h2>
            <div className="panel-sub">Admit vehicle, score best multi-floor bay, and issue digital pass</div>
          </div>
        </div>

        <form onSubmit={handleCheckIn} className="stack-gap" style={{ gap: 14 }}>
          <div className="form-grid">
            <div className="form-field">
              <label className="form-label">Synthetic Vehicle Tag</label>
              <input
                className="input mono"
                required
                value={vehicleTag}
                onChange={(e) => setVehicleTag(e.target.value.toUpperCase())}
                placeholder="TAG-4821"
              />
            </div>
            <div className="form-field">
              <label className="form-label">Vehicle Category</label>
              <select
                className="select"
                value={vehicleCategory}
                onChange={(e) => {
                  const v = e.target.value as VehicleCategory;
                  setVehicleCategory(v);
                  if (v === 'EV') {
                    setNeedsEv(true);
                    setStartEvCharge(true);
                  }
                }}
              >
                <option value="SEDAN">Sedan</option>
                <option value="COMPACT">Compact</option>
                <option value="SUV">SUV / Crossover</option>
                <option value="VAN">Utility Van (&ge;235cm)</option>
                <option value="EV">Electric Vehicle (EV)</option>
                <option value="MOTORCYCLE">Motorcycle</option>
                <option value="ACCESSIBLE">Accessible</option>
              </select>
            </div>
            <div className="form-field">
              <label className="form-label">Entry Gate</label>
              <select
                className="select"
                value={entryGateCode}
                onChange={(e) => setEntryGateCode(e.target.value)}
              >
                {entryGates.map((g) => (
                  <option key={g.id} value={g.gate_code}>
                    {g.gate_code} — {g.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="form-field">
              <label className="form-label">Preferred Floor (Optional)</label>
              <select
                className="select"
                value={preferredFloorId}
                onChange={(e) => setPreferredFloorId(e.target.value)}
              >
                <option value="">Auto Load-Balance All Floors</option>
                {floors.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.code} — {f.name} ({f.available_slots} free)
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="form-grid">
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={preferElevator}
                onChange={(e) => setPreferElevator(e.target.checked)}
              />
              Prioritize elevator core proximity
            </label>
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={preferExit}
                onChange={(e) => setPreferExit(e.target.checked)}
              />
              Prioritize fast exit ramp
            </label>
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={needsEv}
                onChange={(e) => setNeedsEv(e.target.checked)}
              />
              Require EV charger bay
            </label>
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={needsCovered}
                onChange={(e) => setNeedsCovered(e.target.checked)}
              />
              Covered deck only
            </label>
          </div>

          <div className="form-grid">
            <div className="form-field">
              <label className="form-label">Facility Pass Code (Optional)</label>
              <input
                className="input mono"
                value={passCode}
                onChange={(e) => setPassCode(e.target.value.toUpperCase())}
                placeholder="PASS-1001"
              />
            </div>
            <div className="form-field" style={{ justifyContent: 'flex-end' }}>
              <label className="checkbox-row" style={{ paddingBottom: 8 }}>
                <input
                  type="checkbox"
                  checked={startEvCharge}
                  onChange={(e) => setStartEvCharge(e.target.checked)}
                />
                Auto-start EV charging on entry
              </label>
            </div>
          </div>

          <div style={{ display: 'flex', gap: 10 }}>
            <button
              type="button"
              className="btn"
              onClick={handlePreviewAllocation}
              disabled={busyIn}
            >
              <Sparkles size={15} color="#38bdf8" />
              Score Optimal Bays
            </button>
            <button type="submit" className="btn btn-primary" style={{ flex: 1 }} disabled={busyIn}>
              <CheckCircle2 size={15} />
              Issue Ticket & Open Entry Gate
            </button>
          </div>
        </form>

        {recommendations.length > 0 && (
          <div style={{ marginTop: 16 }}>
            <div className="form-label" style={{ marginBottom: 8 }}>
              Top Ranked Multi-Floor Candidates (Click to lock selection)
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {recommendations.map((rec) => (
                <button
                  key={rec.slot_id}
                  type="button"
                  onClick={() => setSelectedRecSlotId(rec.slot_id)}
                  style={{
                    textAlign: 'left',
                    padding: '10px 12px',
                    borderRadius: 8,
                    border:
                      selectedRecSlotId === rec.slot_id
                        ? '1.5px solid #38bdf8'
                        : '1px solid var(--border-subtle)',
                    background:
                      selectedRecSlotId === rec.slot_id
                        ? 'rgba(56,189,248,0.12)'
                        : 'var(--bg-elevated)',
                    color: 'var(--text-primary)',
                    cursor: 'pointer',
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    gap: 12,
                  }}
                >
                  <div>
                    <div className="mono" style={{ fontWeight: 700, fontSize: 13.5 }}>
                      {rec.slot_code} · Floor {rec.floor_code} ({rec.slot_type})
                    </div>
                    <div style={{ fontSize: 11.5, color: '#94a3b8', marginTop: 2 }}>
                      {rec.reasons.join(' · ')}
                    </div>
                  </div>
                  <span className="badge badge-available">Score {rec.score}</span>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Exit Gate Checkout & Settlement */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">
              <LogOut size={17} color="#38bdf8" />
              Exit Settlement Terminal
            </h2>
            <div className="panel-sub">Select active ticket to calculate dynamic fee & open exit barrier</div>
          </div>
        </div>

        <div className="stack-gap" style={{ gap: 14 }}>
          <div className="form-grid">
            <div className="form-field">
              <label className="form-label">Search Ticket / Vehicle Tag</label>
              <input
                className="input mono"
                placeholder="Filter TKT-... or TAG-..."
                value={ticketQuery}
                onChange={(e) => setTicketQuery(e.target.value)}
              />
            </div>
            <div className="form-field">
              <label className="form-label">Exit Gate</label>
              <select
                className="select"
                value={exitGateCode}
                onChange={(e) => setExitGateCode(e.target.value)}
              >
                {exitGates.map((g) => (
                  <option key={g.id} value={g.gate_code}>
                    {g.gate_code} — {g.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div
            style={{
              maxHeight: 210,
              overflowY: 'auto',
              border: '1px solid var(--border-subtle)',
              borderRadius: 8,
            }}
          >
            <table className="data-table">
              <thead>
                <tr>
                  <th>Ticket</th>
                  <th>Tag</th>
                  <th>Bay</th>
                  <th>Dwell</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {filteredTickets.slice(0, 25).map((t) => (
                  <tr key={t.id}>
                    <td className="mono" style={{ fontSize: 12 }}>{t.ticket_code}</td>
                    <td className="mono">{t.vehicle_tag}</td>
                    <td className="mono">{t.slot_code ?? `#${t.slot_id}`}</td>
                    <td style={{ fontSize: 12, color: '#94a3b8' }}>{formatTimeAgo(t.entry_time)}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => handleGetQuote(t.ticket_code)}
                      >
                        <Calculator size={13} />
                        Quote
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {quote && (
            <div
              style={{
                background: 'var(--bg-elevated)',
                border: '1px solid var(--border-strong)',
                borderRadius: 10,
                padding: 14,
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                <div>
                  <div className="mono" style={{ fontWeight: 700, color: '#38bdf8' }}>
                    {quote.ticket.ticket_code} · {quote.ticket.vehicle_tag}
                  </div>
                  <div style={{ fontSize: 12, color: '#94a3b8' }}>
                    Duration: {formatDuration(quote.breakdown.duration_minutes)} · Billed {quote.breakdown.billable_hours}h
                  </div>
                </div>
                <label className="checkbox-row" style={{ fontSize: 12 }}>
                  <input
                    type="checkbox"
                    checked={lostTicket}
                    onChange={(e) => {
                      setLostTicket(e.target.checked);
                      handleGetQuote(quote.ticket.ticket_code, e.target.checked);
                    }}
                  />
                  Lost Ticket
                </label>
              </div>

              <div style={{ fontSize: 12.5, display: 'flex', flexDirection: 'column', gap: 5 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span>Base Fee ({formatCurrency(quote.breakdown.hourly_rate)}/hr)</span>
                  <span className="mono">{formatCurrency(quote.breakdown.base_fee)}</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span>
                    Peak/Surge {quote.breakdown.peak_applied ? '[Peak]' : ''}{' '}
                    {quote.breakdown.surge_applied ? '[Surge]' : ''}
                  </span>
                  <span className="mono">{formatCurrency(quote.breakdown.surge_fee)}</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span>EV Energy ({quote.breakdown.ev_kwh_consumed} kWh)</span>
                  <span className="mono">{formatCurrency(quote.breakdown.ev_energy_fee)}</span>
                </div>
                {quote.breakdown.discount_amount > 0 && (
                  <div style={{ display: 'flex', justifyContent: 'space-between', color: '#34d399' }}>
                    <span>Facility Pass Discount</span>
                    <span className="mono">-{formatCurrency(quote.breakdown.discount_amount)}</span>
                  </div>
                )}
                <div
                  style={{
                    borderTop: '1px solid var(--border-subtle)',
                    paddingTop: 8,
                    marginTop: 4,
                    display: 'flex',
                    justifyContent: 'space-between',
                    fontSize: 16,
                    fontWeight: 700,
                  }}
                >
                  <span>Amount Due</span>
                  <span className="mono" style={{ color: '#34d399' }}>
                    {formatCurrency(quote.breakdown.total_fee)}
                  </span>
                </div>
              </div>

              <div style={{ display: 'flex', gap: 10, marginTop: 12 }}>
                <select
                  className="select"
                  value={paymentMethod}
                  onChange={(e) => setPaymentMethod(e.target.value)}
                >
                  <option value="CARD_TERMINAL">Card Terminal</option>
                  <option value="KIOSK_TAP">Kiosk NFC Tap</option>
                  <option value="MOBILE_PAY">Mobile Pay</option>
                  <option value="AUTOMATED_PASS">Automated Pass</option>
                </select>
                <button
                  type="button"
                  className="btn btn-emerald"
                  disabled={busyOut}
                  onClick={handleCheckout}
                >
                  <Ticket size={15} />
                  Settle & Open Exit
                  <ArrowRight size={14} />
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {modalTicket && (
        <DigitalTicketModal
          ticket={modalTicket.ticket}
          breakdown={modalTicket.breakdown}
          onClose={() => setModalTicket(null)}
        />
      )}
    </div>
  );
};
