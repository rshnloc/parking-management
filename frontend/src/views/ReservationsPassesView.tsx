import React, { useState } from 'react';
import { CalendarPlus, CheckCircle, CreditCard, Trash2, XCircle } from 'lucide-react';
import { api } from '../api/client';
import type {
  FloorSummaryOut,
  ParkingPassOut,
  PassTier,
  ReservationOut,
  VehicleCategory,
} from '../types/parking';
import { formatShortDateTime } from '../utils/formatters';

interface ReservationsPassesViewProps {
  floors: FloorSummaryOut[];
  reservations: ReservationOut[];
  passes: ParkingPassOut[];
  onUpdated: (message: string) => void;
  onError: (message: string) => void;
}

export const ReservationsPassesView: React.FC<ReservationsPassesViewProps> = ({
  floors,
  reservations,
  passes,
  onUpdated,
  onError,
}) => {
  const [activeTab, setActiveTab] = useState<'reservations' | 'passes'>('reservations');

  // Reservation Form
  const [resTag, setResTag] = useState(`TAG-R${Math.floor(300 + Math.random() * 600)}`);
  const [resCat, setResCat] = useState<VehicleCategory>('SEDAN');
  const [resFloorId, setResFloorId] = useState<string>('');
  const [resHours, setResHours] = useState<number>(4);
  const [resEv, setResEv] = useState(false);
  const [resAcc, setResAcc] = useState(false);
  const [resNotes, setResNotes] = useState('');

  // Pass Form
  const [passTag, setPassTag] = useState(`TAG-P${Math.floor(200 + Math.random() * 700)}`);
  const [passTier, setPassTier] = useState<PassTier>('COMMUTER');
  const [passCat, setPassCat] = useState<VehicleCategory>('SEDAN');
  const [passFloorId, setPassFloorId] = useState<string>('');
  const [passDays, setPassDays] = useState<number>(30);

  const [busy, setBusy] = useState(false);

  const handleCreateReservation = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const created = await api.createReservation({
        vehicle_tag: resTag,
        vehicle_category: resCat,
        preferred_floor_id: resFloorId ? Number(resFloorId) : null,
        requires_ev: resEv,
        requires_accessible: resAcc,
        duration_hours: resHours,
        notes: resNotes.trim() || undefined,
      });
      setResTag(`TAG-R${Math.floor(300 + Math.random() * 600)}`);
      setResNotes('');
      onUpdated(`Confirmed reservation ${created.reservation_code} on ${created.slot_code}`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Reservation failed');
    } finally {
      setBusy(false);
    }
  };

  const handleReservationCheckIn = async (code: string) => {
    setBusy(true);
    try {
      const res = await api.checkInReservation(code);
      onUpdated(`Checked in ${code} -> ${res.recommendation.slot_code}`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Check-in failed');
    } finally {
      setBusy(false);
    }
  };

  const handleCancelReservation = async (code: string) => {
    setBusy(true);
    try {
      await api.cancelReservation(code);
      onUpdated(`Cancelled reservation ${code}`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Cancellation failed');
    } finally {
      setBusy(false);
    }
  };

  const handleExpireStale = async () => {
    setBusy(true);
    try {
      const res = await api.expireStaleReservations();
      onUpdated(`Expired ${res.expired_count} stale reservation hold(s)`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Sweep failed');
    } finally {
      setBusy(false);
    }
  };

  const handleCreatePass = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const created = await api.createPass({
        tier: passTier,
        vehicle_tag: passTag,
        vehicle_category: passCat,
        preferred_floor_id: passFloorId ? Number(passFloorId) : null,
        valid_days: passDays,
      });
      setPassTag(`TAG-P${Math.floor(200 + Math.random() * 700)}`);
      onUpdated(`Issued anonymous facility pass ${created.pass_code}`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Failed to issue pass');
    } finally {
      setBusy(false);
    }
  };

  const handleTogglePass = async (id: number) => {
    setBusy(true);
    try {
      const updated = await api.togglePass(id);
      onUpdated(`Pass ${updated.pass_code} is now ${updated.is_active ? 'ACTIVE' : 'SUSPENDED'}`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Failed to toggle pass');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack-gap">
      <div style={{ display: 'flex', gap: 10 }}>
        <button
          type="button"
          className={`btn ${activeTab === 'reservations' ? 'btn-primary' : ''}`}
          onClick={() => setActiveTab('reservations')}
        >
          <CalendarPlus size={15} />
          Slot Reservations ({reservations.filter((r) => r.status === 'CONFIRMED').length} active)
        </button>
        <button
          type="button"
          className={`btn ${activeTab === 'passes' ? 'btn-primary' : ''}`}
          onClick={() => setActiveTab('passes')}
        >
          <CreditCard size={15} />
          Anonymous Facility Passes ({passes.length})
        </button>
      </div>

      {activeTab === 'reservations' ? (
        <div className="grid-main-side">
          <div className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">Reservation Ledger</h2>
                <div className="panel-sub">Pre-allocated slot holds indexed by synthetic vehicle tag</div>
              </div>
              <button type="button" className="btn btn-sm" onClick={handleExpireStale} disabled={busy}>
                <Trash2 size={13} />
                Sweep Expired
              </button>
            </div>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Code</th>
                    <th>Tag</th>
                    <th>Bay</th>
                    <th>Window</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {reservations.map((r) => (
                    <tr key={r.id}>
                      <td className="mono" style={{ color: '#c4b5fd', fontWeight: 700 }}>{r.reservation_code}</td>
                      <td className="mono">{r.vehicle_tag}</td>
                      <td className="mono">
                        {r.floor_code ?? '—'} · <strong>{r.slot_code ?? `#${r.slot_id}`}</strong>
                      </td>
                      <td style={{ fontSize: 12, color: '#94a3b8' }}>
                        {formatShortDateTime(r.start_time)} → {formatShortDateTime(r.end_time)}
                      </td>
                      <td>
                        <span
                          className={`badge ${
                            r.status === 'CONFIRMED'
                              ? 'badge-reserved'
                              : r.status === 'CHECKED_IN'
                                ? 'badge-available'
                                : 'badge-maintenance'
                          }`}
                        >
                          {r.status}
                        </span>
                      </td>
                      <td>
                        {r.status === 'CONFIRMED' && (
                          <div style={{ display: 'flex', gap: 6 }}>
                            <button
                              type="button"
                              className="btn btn-emerald btn-sm"
                              disabled={busy}
                              onClick={() => handleReservationCheckIn(r.reservation_code)}
                            >
                              <CheckCircle size={13} />
                              Admit
                            </button>
                            <button
                              type="button"
                              className="btn btn-rose btn-sm"
                              disabled={busy}
                              onClick={() => handleCancelReservation(r.reservation_code)}
                            >
                              <XCircle size={13} />
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">New Advance Hold</h2>
                <div className="panel-sub">Auto-assigns optimal compatible bay without PII</div>
              </div>
            </div>
            <form onSubmit={handleCreateReservation} className="stack-gap" style={{ gap: 12 }}>
              <div className="form-field">
                <label className="form-label">Vehicle Tag</label>
                <input
                  className="input mono"
                  required
                  value={resTag}
                  onChange={(e) => setResTag(e.target.value.toUpperCase())}
                />
              </div>
              <div className="form-grid">
                <div className="form-field">
                  <label className="form-label">Category</label>
                  <select
                    className="select"
                    value={resCat}
                    onChange={(e) => setResCat(e.target.value as VehicleCategory)}
                  >
                    <option value="SEDAN">Sedan</option>
                    <option value="COMPACT">Compact</option>
                    <option value="SUV">SUV</option>
                    <option value="EV">EV</option>
                    <option value="VAN">Van</option>
                    <option value="ACCESSIBLE">Accessible</option>
                  </select>
                </div>
                <div className="form-field">
                  <label className="form-label">Duration (Hours)</label>
                  <input
                    className="input mono"
                    type="number"
                    min={1}
                    max={72}
                    value={resHours}
                    onChange={(e) => setResHours(Number(e.target.value))}
                  />
                </div>
              </div>
              <div className="form-field">
                <label className="form-label">Preferred Deck</label>
                <select
                  className="select"
                  value={resFloorId}
                  onChange={(e) => setResFloorId(e.target.value)}
                >
                  <option value="">Any Optimal Floor</option>
                  {floors.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.code} — {f.name}
                    </option>
                  ))}
                </select>
              </div>
              <label className="checkbox-row">
                <input type="checkbox" checked={resEv} onChange={(e) => setResEv(e.target.checked)} />
                Require EV Charger
              </label>
              <label className="checkbox-row">
                <input type="checkbox" checked={resAcc} onChange={(e) => setResAcc(e.target.checked)} />
                Require Accessible Bay
              </label>
              <div className="form-field">
                <label className="form-label">Operational Note</label>
                <input
                  className="input"
                  value={resNotes}
                  onChange={(e) => setResNotes(e.target.value)}
                  placeholder="Optional hold note"
                />
              </div>
              <button type="submit" className="btn btn-primary" disabled={busy}>
                Reserve Slot
              </button>
            </form>
          </div>
        </div>
      ) : (
        <div className="grid-main-side">
          <div className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">Facility Pass Registry</h2>
                <div className="panel-sub">Tag-bound automated passes (zero personal or contact data stored)</div>
              </div>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Pass ID</th>
                    <th>Tier</th>
                    <th>Vehicle Tag</th>
                    <th>Discount</th>
                    <th>Entries</th>
                    <th>Status</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {passes.map((p) => (
                    <tr key={p.id}>
                      <td className="mono" style={{ color: '#38bdf8', fontWeight: 700 }}>{p.pass_code}</td>
                      <td className="mono">{p.tier}</td>
                      <td className="mono">{p.vehicle_tag} ({p.vehicle_category})</td>
                      <td className="mono" style={{ color: '#34d399' }}>{p.discount_pct}%</td>
                      <td className="mono">{p.monthly_entries}</td>
                      <td>
                        <span className={`badge ${p.is_active ? 'badge-available' : 'badge-fault'}`}>
                          {p.is_active ? 'ACTIVE' : 'SUSPENDED'}
                        </span>
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-sm"
                          disabled={busy}
                          onClick={() => handleTogglePass(p.id)}
                        >
                          {p.is_active ? 'Suspend' : 'Activate'}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">Issue New Pass</h2>
                <div className="panel-sub">Bind discount tier to synthetic vehicle tag</div>
              </div>
            </div>
            <form onSubmit={handleCreatePass} className="stack-gap" style={{ gap: 12 }}>
              <div className="form-field">
                <label className="form-label">Vehicle Tag</label>
                <input
                  className="input mono"
                  required
                  value={passTag}
                  onChange={(e) => setPassTag(e.target.value.toUpperCase())}
                />
              </div>
              <div className="form-grid">
                <div className="form-field">
                  <label className="form-label">Pass Tier</label>
                  <select
                    className="select"
                    value={passTier}
                    onChange={(e) => setPassTier(e.target.value as PassTier)}
                  >
                    <option value="COMMUTER">Commuter (20%)</option>
                    <option value="EV_PRIORITY">EV Priority (25%)</option>
                    <option value="FLEET">Fleet (30%)</option>
                    <option value="ALL_ACCESS">All Access (35%)</option>
                  </select>
                </div>
                <div className="form-field">
                  <label className="form-label">Category</label>
                  <select
                    className="select"
                    value={passCat}
                    onChange={(e) => setPassCat(e.target.value as VehicleCategory)}
                  >
                    <option value="SEDAN">Sedan</option>
                    <option value="EV">EV</option>
                    <option value="SUV">SUV</option>
                    <option value="COMPACT">Compact</option>
                    <option value="VAN">Van</option>
                  </select>
                </div>
              </div>
              <div className="form-grid">
                <div className="form-field">
                  <label className="form-label">Preferred Deck</label>
                  <select
                    className="select"
                    value={passFloorId}
                    onChange={(e) => setPassFloorId(e.target.value)}
                  >
                    <option value="">Any Deck</option>
                    {floors.map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.code} — {f.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-field">
                  <label className="form-label">Validity (Days)</label>
                  <input
                    className="input mono"
                    type="number"
                    min={1}
                    max={365}
                    value={passDays}
                    onChange={(e) => setPassDays(Number(e.target.value))}
                  />
                </div>
              </div>
              <button type="submit" className="btn btn-primary" disabled={busy}>
                Issue Facility Pass
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
