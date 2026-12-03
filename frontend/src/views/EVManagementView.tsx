import React, { useState } from 'react';
import { BatteryCharging, Cpu, PowerOff, Thermometer, Zap } from 'lucide-react';
import { api } from '../api/client';
import type { EVChargerOut, EVFloorLoadOut } from '../types/parking';

interface EVManagementViewProps {
  chargers: EVChargerOut[];
  floorLoads: EVFloorLoadOut[];
  onUpdated: (message: string) => void;
  onError: (message: string) => void;
}

export const EVManagementView: React.FC<EVManagementViewProps> = ({
  chargers,
  floorLoads,
  onUpdated,
  onError,
}) => {
  const [floorFilter, setFloorFilter] = useState<string>('ALL');
  const [busyId, setBusyId] = useState<number | null>(null);

  const visibleChargers = chargers.filter((c) =>
    floorFilter === 'ALL' ? true : c.floor_code === floorFilter,
  );

  const handleStart = async (charger: EVChargerOut) => {
    setBusyId(charger.id);
    try {
      await api.startEvCharger(charger.id, 90);
      onUpdated(`Activated ${charger.charger_code}`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Failed to start charger');
    } finally {
      setBusyId(null);
    }
  };

  const handleStop = async (charger: EVChargerOut) => {
    setBusyId(charger.id);
    try {
      await api.stopEvCharger(charger.id);
      onUpdated(`Stopped ${charger.charger_code}`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Failed to stop charger');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="stack-gap">
      {/* Per-Floor Transformer Load Budget */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">
              <Cpu size={17} color="#38bdf8" />
              Per-Floor Transformer Power Budgets & Dynamic Load Balancing
            </h2>
            <div className="panel-sub">
              Chargers automatically throttle proportionally when floor aggregate demand exceeds kW budget
            </div>
          </div>
        </div>
        <div className="grid-2">
          {floorLoads.map((fl) => (
            <div
              key={fl.floor_id}
              style={{
                background: 'var(--bg-elevated)',
                border: '1px solid var(--border-subtle)',
                borderRadius: 10,
                padding: 14,
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                <div>
                  <strong className="mono" style={{ color: '#38bdf8', marginRight: 8 }}>
                    {fl.floor_code}
                  </strong>
                  <span>{fl.floor_name}</span>
                </div>
                <span className="mono" style={{ fontSize: 12.5 }}>
                  {fl.allocated_kw} / {fl.power_budget_kw} kW ({fl.utilization_pct}%)
                </span>
              </div>
              <div
                style={{
                  height: 10,
                  borderRadius: 99,
                  background: 'rgba(148,163,184,0.14)',
                  overflow: 'hidden',
                }}
              >
                <div
                  style={{
                    width: `${Math.min(100, fl.utilization_pct)}%`,
                    height: '100%',
                    background:
                      fl.utilization_pct >= 85
                        ? 'linear-gradient(90deg, #f59e0b, #f43f5e)'
                        : 'linear-gradient(90deg, #06b6d4, #3b82f6)',
                  }}
                />
              </div>
              <div style={{ fontSize: 11.5, color: '#94a3b8', marginTop: 6 }}>
                {fl.active_chargers} of {fl.total_chargers} EVSE bays actively delivering power
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* EVSE Charger Grid */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">
              <Zap size={17} color="#10b981" />
              EVSE Charge Stations ({visibleChargers.length})
            </h2>
          </div>
          <select
            className="select"
            style={{ width: 170 }}
            value={floorFilter}
            onChange={(e) => setFloorFilter(e.target.value)}
          >
            <option value="ALL">All EV Decks</option>
            {floorLoads.map((fl) => (
              <option key={fl.floor_id} value={fl.floor_code}>
                Deck {fl.floor_code}
              </option>
            ))}
          </select>
        </div>

        <div className="grid-3">
          {visibleChargers.map((ch) => {
            const isCharging = ch.status === 'CHARGING' || ch.status === 'THROTTLED';
            return (
              <div
                key={ch.id}
                style={{
                  background: 'var(--bg-elevated)',
                  border: `1px solid ${isCharging ? 'rgba(56,189,248,0.45)' : 'var(--border-subtle)'}`,
                  borderRadius: 10,
                  padding: 14,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 10,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div>
                    <div className="mono" style={{ fontWeight: 700, fontSize: 14 }}>{ch.charger_code}</div>
                    <div style={{ fontSize: 11.5, color: '#94a3b8' }}>
                      Bay {ch.slot_code} · {ch.connector_type} · {ch.max_power_kw} kW
                    </div>
                  </div>
                  <span
                    className={`badge ${
                      ch.status === 'CHARGING'
                        ? 'badge-occupied'
                        : ch.status === 'THROTTLED'
                          ? 'badge-maintenance'
                          : ch.status === 'OFFLINE'
                            ? 'badge-fault'
                            : 'badge-available'
                    }`}
                  >
                    {ch.status}
                  </span>
                </div>

                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11.5, marginBottom: 4 }}>
                    <span>Battery SoC</span>
                    <span className="mono">{ch.current_soc_pct}% / {ch.target_soc_pct}%</span>
                  </div>
                  <div style={{ height: 7, background: 'rgba(148,163,184,0.14)', borderRadius: 99, overflow: 'hidden' }}>
                    <div
                      style={{
                        width: `${ch.current_soc_pct}%`,
                        height: '100%',
                        background: isCharging ? '#10b981' : '#64748b',
                      }}
                    />
                  </div>
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, color: '#94a3b8' }}>
                  <span className="mono">Draw: {ch.allocated_power_kw} kW</span>
                  <span className="mono">Session: {ch.session_kwh} kWh</span>
                  <span className="mono" style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                    <Thermometer size={12} />
                    {ch.temperature_c}°C
                  </span>
                </div>

                <div style={{ display: 'flex', gap: 8, marginTop: 'auto' }}>
                  {isCharging ? (
                    <button
                      type="button"
                      className="btn btn-amber btn-sm"
                      style={{ flex: 1 }}
                      disabled={busyId === ch.id}
                      onClick={() => handleStop(ch)}
                    >
                      <PowerOff size={13} />
                      Stop Session
                    </button>
                  ) : (
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      style={{ flex: 1 }}
                      disabled={busyId === ch.id || ch.status === 'OFFLINE'}
                      onClick={() => handleStart(ch)}
                    >
                      <BatteryCharging size={13} />
                      Start Charge
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
