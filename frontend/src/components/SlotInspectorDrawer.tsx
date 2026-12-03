import React, { useState } from 'react';
import { ArrowRightLeft, BatteryCharging, CheckCircle2, LogOut, Wrench, X, Zap } from 'lucide-react';
import { api } from '../api/client';
import type { FloorSummaryOut, SlotOut, SlotStatus, VehicleCategory } from '../types/parking';
import { formatDuration, formatTimeAgo, SLOT_STATUS_LABELS } from '../utils/formatters';

interface SlotInspectorDrawerProps {
  slot: SlotOut | null;
  floor: FloorSummaryOut | null;
  availableSlots: SlotOut[];
  onClose: () => void;
  onChanged: (message: string) => void;
  onError: (message: string) => void;
}

export const SlotInspectorDrawer: React.FC<SlotInspectorDrawerProps> = ({
  slot,
  floor,
  availableSlots,
  onClose,
  onChanged,
  onError,
}) => {
  const [quickTag, setQuickTag] = useState(`TAG-${Math.floor(1000 + Math.random() * 8999)}`);
  const [quickCategory, setQuickCategory] = useState<VehicleCategory>('SEDAN');
  const [relocateTargetId, setRelocateTargetId] = useState<string>('');
  const [maintReason, setMaintReason] = useState('Bay inspection / sensor calibration');
  const [busy, setBusy] = useState(false);

  if (!slot) return null;

  const handleQuickPark = async () => {
    setBusy(true);
    try {
      const res = await api.checkInVehicle({
        vehicle_tag: quickTag,
        vehicle_category: slot.has_ev_charger ? 'EV' : quickCategory,
        slot_id: slot.id,
        start_ev_charging: slot.has_ev_charger,
      });
      onChanged(`Checked in ${res.ticket.vehicle_tag} into ${slot.slot_code}`);
      onClose();
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Check-in failed');
    } finally {
      setBusy(false);
    }
  };

  const handleCheckout = async () => {
    if (!slot.active_ticket) return;
    setBusy(true);
    try {
      const res = await api.checkoutVehicle(slot.active_ticket.ticket_code, {
        exit_gate_code: 'GATE-OUT-E',
        payment_method: 'CARD_TERMINAL',
        lost_ticket: false,
      });
      onChanged(`Checked out ${res.ticket.vehicle_tag} ($${res.breakdown.total_fee.toFixed(2)})`);
      onClose();
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Checkout failed');
    } finally {
      setBusy(false);
    }
  };

  const handleRelocate = async () => {
    if (!slot.active_ticket || !relocateTargetId) return;
    setBusy(true);
    try {
      await api.relocateTicket(slot.active_ticket.ticket_code, Number(relocateTargetId));
      onChanged(`Relocated ${slot.active_ticket.vehicle_tag} from ${slot.slot_code}`);
      onClose();
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Relocation failed');
    } finally {
      setBusy(false);
    }
  };

  const handleStatusChange = async (newStatus: SlotStatus) => {
    setBusy(true);
    try {
      await api.updateSlotStatus(slot.id, newStatus, maintReason);
      onChanged(`Slot ${slot.slot_code} updated to ${newStatus}`);
      onClose();
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Failed to update slot status');
    } finally {
      setBusy(false);
    }
  };

  const handleChargerToggle = async () => {
    if (!slot.charger) return;
    setBusy(true);
    try {
      if (slot.charger.status === 'CHARGING' || slot.charger.status === 'THROTTLED') {
        await api.stopEvCharger(slot.charger.id);
        onChanged(`Stopped EV charger ${slot.charger.charger_code}`);
      } else {
        await api.startEvCharger(slot.charger.id, 90);
        onChanged(`Started EV charger ${slot.charger.charger_code}`);
      }
    } catch (err) {
      onError(err instanceof Error ? err.message : 'EV action failed');
    } finally {
      setBusy(false);
    }
  };

  const activeMins = slot.active_ticket
    ? Math.max(1, Math.round((Date.now() - new Date(slot.active_ticket.entry_time).getTime()) / 60000))
    : 0;

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
        <div className="panel-header" style={{ marginBottom: 4 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <h2 className="mono" style={{ margin: 0, fontSize: 20 }}>
                {slot.slot_code}
              </h2>
              <span className={`badge badge-${slot.status.toLowerCase()}`}>
                {SLOT_STATUS_LABELS[slot.status]}
              </span>
            </div>
            <div className="panel-sub" style={{ marginTop: 3 }}>
              {floor ? `${floor.name} (${floor.code})` : `Floor #${slot.floor_id}`} · {slot.slot_type}
            </div>
          </div>
          <button type="button" className="btn btn-sm" onClick={onClose}>
            <X size={16} />
          </button>
        </div>

        {/* Bay Telemetry */}
        <div className="panel" style={{ padding: 14, background: 'var(--bg-elevated)' }}>
          <div className="form-grid" style={{ gap: 10, fontSize: 12.5 }}>
            <div>
              <span style={{ color: '#64748b' }}>Elevator Walk:</span>{' '}
              <strong className="mono">{slot.distance_to_elevator_m}m</strong>
            </div>
            <div>
              <span style={{ color: '#64748b' }}>Exit Ramp:</span>{' '}
              <strong className="mono">{slot.distance_to_exit_m}m</strong>
            </div>
            <div>
              <span style={{ color: '#64748b' }}>Sensor Health:</span>{' '}
              <strong className="mono" style={{ color: slot.sensor_online ? '#34d399' : '#fb7185' }}>
                {slot.sensor_online ? `${slot.sensor_health}% ONLINE` : 'OFFLINE'}
              </strong>
            </div>
            <div>
              <span style={{ color: '#64748b' }}>Coverage:</span>{' '}
              <strong>{slot.is_covered ? 'Covered Deck' : 'Open Rooftop'}</strong>
            </div>
          </div>
        </div>

        {/* EV Charger Section */}
        {slot.charger && (
          <div className="panel" style={{ padding: 14, background: 'var(--bg-elevated)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
              <strong style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13.5 }}>
                <Zap size={15} color="#38bdf8" />
                {slot.charger.charger_code} ({slot.charger.connector_type})
              </strong>
              <span className="badge badge-occupied">{slot.charger.status}</span>
            </div>
            <div className="form-grid" style={{ fontSize: 12.5, marginBottom: 10 }}>
              <div>
                Power: <strong className="mono">{slot.charger.allocated_power_kw} / {slot.charger.max_power_kw} kW</strong>
              </div>
              <div>
                Battery SoC: <strong className="mono">{slot.charger.current_soc_pct}% → {slot.charger.target_soc_pct}%</strong>
              </div>
              <div>
                Session: <strong className="mono">{slot.charger.session_kwh} kWh</strong>
              </div>
              <div>
                Temp: <strong className="mono">{slot.charger.temperature_c}°C</strong>
              </div>
            </div>
            {slot.status === 'OCCUPIED' && (
              <button
                type="button"
                className="btn btn-sm btn-primary"
                disabled={busy}
                onClick={handleChargerToggle}
                style={{ width: '100%' }}
              >
                <BatteryCharging size={14} />
                {slot.charger.status === 'CHARGING' || slot.charger.status === 'THROTTLED'
                  ? 'Stop EV Charging'
                  : 'Start EV Charging'}
              </button>
            )}
          </div>
        )}

        {/* Active Vehicle Ticket */}
        {slot.active_ticket && (
          <div className="panel" style={{ padding: 14, background: 'var(--bg-elevated)' }}>
            <div style={{ fontWeight: 650, fontSize: 13.5, marginBottom: 8 }}>Active Parking Session</div>
            <div style={{ fontSize: 12.5, display: 'flex', flexDirection: 'column', gap: 4 }}>
              <div>
                Ticket: <strong className="mono" style={{ color: '#38bdf8' }}>{slot.active_ticket.ticket_code}</strong>
              </div>
              <div>
                Vehicle Tag: <strong className="mono">{slot.active_ticket.vehicle_tag}</strong> ({slot.active_ticket.vehicle_category})
              </div>
              <div>
                Dwell Time: <strong>{formatDuration(activeMins)}</strong> ({formatTimeAgo(slot.active_ticket.entry_time)})
              </div>
            </div>

            <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
              <button
                type="button"
                className="btn btn-emerald btn-sm"
                style={{ flex: 1 }}
                disabled={busy}
                onClick={handleCheckout}
              >
                <LogOut size={14} />
                Quick Checkout
              </button>
            </div>

            <div style={{ marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--border-subtle)' }}>
              <div className="form-label" style={{ marginBottom: 6 }}>Relocate Vehicle to Another Bay</div>
              <div style={{ display: 'flex', gap: 8 }}>
                <select
                  className="select"
                  value={relocateTargetId}
                  onChange={(e) => setRelocateTargetId(e.target.value)}
                >
                  <option value="">Select available bay...</option>
                  {availableSlots.slice(0, 40).map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.slot_code} ({s.slot_type})
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="btn btn-sm"
                  disabled={!relocateTargetId || busy}
                  onClick={handleRelocate}
                >
                  <ArrowRightLeft size={14} />
                  Move
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Quick Check-In for Available Slot */}
        {slot.status === 'AVAILABLE' && (
          <div className="panel" style={{ padding: 14, background: 'var(--bg-elevated)' }}>
            <div style={{ fontWeight: 650, fontSize: 13.5, marginBottom: 10 }}>Direct Bay Check-In</div>
            <div className="form-grid">
              <div className="form-field">
                <label className="form-label">Vehicle Tag</label>
                <input
                  className="input mono"
                  value={quickTag}
                  onChange={(e) => setQuickTag(e.target.value.toUpperCase())}
                />
              </div>
              <div className="form-field">
                <label className="form-label">Category</label>
                <select
                  className="select"
                  value={slot.has_ev_charger ? 'EV' : quickCategory}
                  onChange={(e) => setQuickCategory(e.target.value as VehicleCategory)}
                >
                  <option value="SEDAN">Sedan</option>
                  <option value="COMPACT">Compact</option>
                  <option value="SUV">SUV</option>
                  <option value="VAN">Van</option>
                  <option value="EV">EV</option>
                  <option value="MOTORCYCLE">Motorcycle</option>
                  <option value="ACCESSIBLE">Accessible</option>
                </select>
              </div>
            </div>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              style={{ width: '100%', marginTop: 12 }}
              disabled={busy}
              onClick={handleQuickPark}
            >
              <CheckCircle2 size={14} />
              Assign Bay {slot.slot_code}
            </button>
          </div>
        )}

        {/* Maintenance / Sensor Controls */}
        {slot.status !== 'OCCUPIED' && (
          <div className="panel" style={{ padding: 14, background: 'var(--bg-elevated)' }}>
            <div style={{ fontWeight: 650, fontSize: 13.5, marginBottom: 8 }}>Bay State Controls</div>
            <input
              className="input"
              value={maintReason}
              onChange={(e) => setMaintReason(e.target.value)}
              placeholder="Status note..."
              style={{ marginBottom: 10 }}
            />
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              {slot.status !== 'AVAILABLE' && (
                <button
                  type="button"
                  className="btn btn-emerald btn-sm"
                  disabled={busy}
                  onClick={() => handleStatusChange('AVAILABLE')}
                >
                  Restore Available
                </button>
              )}
              {slot.status !== 'MAINTENANCE' && (
                <button
                  type="button"
                  className="btn btn-amber btn-sm"
                  disabled={busy}
                  onClick={() => handleStatusChange('MAINTENANCE')}
                >
                  <Wrench size={13} />
                  Lock Maintenance
                </button>
              )}
              {slot.status !== 'FAULT' && (
                <button
                  type="button"
                  className="btn btn-rose btn-sm"
                  disabled={busy}
                  onClick={() => handleStatusChange('FAULT')}
                >
                  Mark Sensor Fault
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
