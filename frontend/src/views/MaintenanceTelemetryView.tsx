import React, { useState } from 'react';
import { CheckCircle2, ClipboardList, Radio, Wrench } from 'lucide-react';
import { api } from '../api/client';
import type {
  FloorSummaryOut,
  MaintenanceOut,
  MaintenancePriority,
  MaintenanceStatus,
  SlotOut,
  TelemetryEventOut,
} from '../types/parking';
import { formatClockTime } from '../utils/formatters';

interface MaintenanceTelemetryViewProps {
  floors: FloorSummaryOut[];
  slots: SlotOut[];
  workOrders: MaintenanceOut[];
  telemetry: TelemetryEventOut[];
  onUpdated: (message: string) => void;
  onError: (message: string) => void;
}

export const MaintenanceTelemetryView: React.FC<MaintenanceTelemetryViewProps> = ({
  floors,
  slots,
  workOrders,
  telemetry,
  onUpdated,
  onError,
}) => {
  const [targetType, setTargetType] = useState('SLOT');
  const [floorId, setFloorId] = useState<number>(floors[0]?.id ?? 1);
  const [slotId, setSlotId] = useState<string>('');
  const [priority, setPriority] = useState<MaintenancePriority>('MEDIUM');
  const [summary, setSummary] = useState('');
  const [lockTarget, setLockTarget] = useState(true);
  const [busy, setBusy] = useState(false);

  const floorSlots = slots.filter((s) => s.floor_id === floorId && s.status !== 'OCCUPIED');

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const wo = await api.createMaintenance({
        target_type: targetType,
        floor_id: floorId,
        slot_id: slotId ? Number(slotId) : null,
        priority,
        summary,
        lock_target: lockTarget,
      });
      setSummary('');
      setSlotId('');
      onUpdated(`Created work order ${wo.work_order_code}`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Failed to open work order');
    } finally {
      setBusy(false);
    }
  };

  const handleResolve = async (code: string, status: MaintenanceStatus) => {
    setBusy(true);
    try {
      await api.updateMaintenance(
        code,
        status,
        status === 'RESOLVED' ? 'Verified & restored via operations console' : undefined,
      );
      onUpdated(`Work order ${code} -> ${status}`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Failed to update work order');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack-gap">
      <div className="grid-main-side">
        <div className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">
                <ClipboardList size={17} color="#f59e0b" />
                Maintenance Work Orders ({workOrders.length})
              </h2>
              <div className="panel-sub">Lock faulty bays/chargers out of allocation and restore on completion</div>
            </div>
          </div>

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Order</th>
                  <th>Target</th>
                  <th>Priority</th>
                  <th>Summary</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {workOrders.map((wo) => (
                  <tr key={wo.id}>
                    <td className="mono" style={{ fontWeight: 700, color: '#fbbf24' }}>{wo.work_order_code}</td>
                    <td className="mono">
                      {wo.target_type} · {wo.floor_code ?? `#${wo.floor_id}`}
                      {wo.slot_code ? ` (${wo.slot_code})` : ''}
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          wo.priority === 'CRITICAL' || wo.priority === 'HIGH'
                            ? 'badge-fault'
                            : 'badge-maintenance'
                        }`}
                      >
                        {wo.priority}
                      </span>
                    </td>
                    <td style={{ maxWidth: 260 }}>{wo.summary}</td>
                    <td>
                      <span
                        className={`badge ${
                          wo.status === 'RESOLVED' ? 'badge-available' : 'badge-maintenance'
                        }`}
                      >
                        {wo.status}
                      </span>
                    </td>
                    <td>
                      {wo.status !== 'RESOLVED' && (
                        <button
                          type="button"
                          className="btn btn-emerald btn-sm"
                          disabled={busy}
                          onClick={() => handleResolve(wo.work_order_code, 'RESOLVED')}
                        >
                          <CheckCircle2 size={13} />
                          Resolve
                        </button>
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
              <h2 className="panel-title">
                <Wrench size={17} color="#38bdf8" />
                Open Work Order
              </h2>
            </div>
          </div>
          <form onSubmit={handleCreate} className="stack-gap" style={{ gap: 12 }}>
            <div className="form-grid">
              <div className="form-field">
                <label className="form-label">Target Subsystem</label>
                <select
                  className="select"
                  value={targetType}
                  onChange={(e) => setTargetType(e.target.value)}
                >
                  <option value="SLOT">Parking Bay</option>
                  <option value="SENSOR">Ultrasonic Sensor</option>
                  <option value="CHARGER">EV Charger</option>
                  <option value="GATE">Entry/Exit Gate</option>
                  <option value="VENTILATION">Ventilation Fan</option>
                </select>
              </div>
              <div className="form-field">
                <label className="form-label">Priority</label>
                <select
                  className="select"
                  value={priority}
                  onChange={(e) => setPriority(e.target.value as MaintenancePriority)}
                >
                  <option value="LOW">Low</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="HIGH">High</option>
                  <option value="CRITICAL">Critical</option>
                </select>
              </div>
            </div>

            <div className="form-grid">
              <div className="form-field">
                <label className="form-label">Floor</label>
                <select
                  className="select"
                  value={floorId}
                  onChange={(e) => {
                    setFloorId(Number(e.target.value));
                    setSlotId('');
                  }}
                >
                  {floors.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.code} — {f.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="form-field">
                <label className="form-label">Affected Bay (Optional)</label>
                <select
                  className="select"
                  value={slotId}
                  onChange={(e) => setSlotId(e.target.value)}
                >
                  <option value="">Deck-wide / None</option>
                  {floorSlots.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.slot_code} ({s.status})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="form-field">
              <label className="form-label">Issue Summary</label>
              <textarea
                className="textarea"
                rows={3}
                required
                value={summary}
                onChange={(e) => setSummary(e.target.value)}
                placeholder="Describe sensor drift, barrier fault, or bay obstruction..."
              />
            </div>

            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={lockTarget}
                onChange={(e) => setLockTarget(e.target.checked)}
              />
              Immediately lock bay/charger out of service
            </label>

            <button type="submit" className="btn btn-amber" disabled={busy}>
              Create Work Order
            </button>
          </form>
        </div>
      </div>

      {/* Telemetry Event Table */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">
              <Radio size={17} color="#10b981" />
              Facility Telemetry & Audit Log
            </h2>
            <div className="panel-sub">Last {telemetry.length} real-time gate, allocation, EV, and sensor events</div>
          </div>
        </div>
        <div className="table-wrap" style={{ maxHeight: 340, overflowY: 'auto' }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Time</th>
                <th>Severity</th>
                <th>Event Type</th>
                <th>Ticket</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              {telemetry.map((ev) => (
                <tr key={ev.id}>
                  <td className="mono" style={{ fontSize: 12 }}>{formatClockTime(ev.created_at)}</td>
                  <td>
                    <span
                      className={`badge ${
                        ev.severity === 'CRITICAL'
                          ? 'badge-fault'
                          : ev.severity === 'WARNING'
                            ? 'badge-maintenance'
                            : 'badge-occupied'
                      }`}
                    >
                      {ev.severity}
                    </span>
                  </td>
                  <td className="mono" style={{ fontSize: 12 }}>{ev.event_type}</td>
                  <td className="mono" style={{ fontSize: 12, color: '#38bdf8' }}>{ev.ticket_code ?? '—'}</td>
                  <td>{ev.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
