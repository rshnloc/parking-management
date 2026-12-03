import React from 'react';
import {
  Activity,
  Car,
  CheckCircle2,
  Clock,
  DollarSign,
  DoorOpen,
  ShieldAlert,
  Zap,
} from 'lucide-react';
import { FloorStackBars, OccupancyTrendChart } from '../components/Charts';
import { KpiCard } from '../components/KpiCard';
import { api } from '../api/client';
import type {
  AnalyticsDashboardOut,
  GateOut,
  TelemetryEventOut,
  TicketOut,
} from '../types/parking';
import { formatCurrency, formatDuration, formatTimeAgo } from '../utils/formatters';

interface DashboardViewProps {
  dashboard: AnalyticsDashboardOut | null;
  gates: GateOut[];
  telemetry: TelemetryEventOut[];
  activeTickets: TicketOut[];
  onSelectFloor: (floorId: number) => void;
  onActionSuccess: (message: string) => void;
  onActionError: (message: string) => void;
}

export const DashboardView: React.FC<DashboardViewProps> = ({
  dashboard,
  gates,
  telemetry,
  activeTickets,
  onSelectFloor,
  onActionSuccess,
  onActionError,
}) => {
  if (!dashboard) {
    return <div className="panel">Loading facility telemetry...</div>;
  }

  const handleGatePulse = async (gate: GateOut) => {
    try {
      await api.triggerGateAction(gate.id, 'PULSE_OPEN', 'Command center override');
      onActionSuccess(`Barrier pulsed open at ${gate.gate_code}`);
    } catch (err) {
      onActionError(err instanceof Error ? err.message : 'Gate command failed');
    }
  };

  return (
    <div className="stack-gap">
      <div className="kpi-grid">
        <KpiCard
          label="Occupancy Rate"
          value={`${dashboard.occupancy_pct}%`}
          subtext={`${dashboard.occupied_slots} occ · ${dashboard.reserved_slots} res`}
          icon={<Car size={16} color="#38bdf8" />}
          accentColor={dashboard.occupancy_pct >= 80 ? '#f59e0b' : '#38bdf8'}
        />
        <KpiCard
          label="Available Bays"
          value={dashboard.available_slots}
          subtext={`of ${dashboard.total_slots} total capacity`}
          icon={<CheckCircle2 size={16} color="#10b981" />}
          accentColor="#34d399"
        />
        <KpiCard
          label="Today's Revenue"
          value={formatCurrency(dashboard.today_revenue)}
          subtext={`Avg dwell ${formatDuration(Math.round(dashboard.avg_dwell_minutes))}`}
          icon={<DollarSign size={16} color="#10b981" />}
        />
        <KpiCard
          label="Active EV Load"
          value={`${dashboard.ev_total_power_kw} kW`}
          subtext={`${dashboard.ev_chargers_active}/${dashboard.ev_chargers_total} chargers live`}
          icon={<Zap size={16} color="#38bdf8" />}
          accentColor="#38bdf8"
        />
        <KpiCard
          label="Active Tickets"
          value={dashboard.active_tickets_count}
          subtext={`${dashboard.active_reservations_count} upcoming holds`}
          icon={<Clock size={16} color="#a78bfa" />}
        />
        <KpiCard
          label="Maint / Faults"
          value={dashboard.maintenance_slots + dashboard.fault_slots}
          subtext={`${dashboard.open_maintenance_count} open work orders`}
          icon={<ShieldAlert size={16} color="#f59e0b" />}
          accentColor={dashboard.open_maintenance_count > 0 ? '#fbbf24' : '#94a3b8'}
        />
      </div>

      <div className="grid-main-side">
        <div className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">24-Hour Occupancy & 6-Hour Forecast</h2>
              <div className="panel-sub">
                Blue solid: historical utilization · Violet dashed: projected demand · Amber line: 80% surge threshold
              </div>
            </div>
          </div>
          <OccupancyTrendChart
            trend={dashboard.hourly_trend}
            forecast={dashboard.occupancy_forecast}
            totalSlots={dashboard.total_slots}
          />
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">Floor-by-Floor Capacity</h2>
              <div className="panel-sub">Click any floor to open its live blueprint</div>
            </div>
          </div>
          <FloorStackBars floors={dashboard.occupancy_by_floor} onSelectFloor={onSelectFloor} />
        </div>
      </div>

      <div className="grid-2">
        <div className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">
                <DoorOpen size={16} color="#38bdf8" />
                Gate Barriers & LPR Status
              </h2>
              <div className="panel-sub">Direct barrier pulse and camera health across decks</div>
            </div>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Gate</th>
                  <th>Direction</th>
                  <th>Status</th>
                  <th>Cycles</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {gates.map((g) => (
                  <tr key={g.id}>
                    <td>
                      <div className="mono" style={{ fontWeight: 700 }}>{g.gate_code}</div>
                      <div style={{ fontSize: 11.5, color: '#64748b' }}>{g.name}</div>
                    </td>
                    <td><span className="mono">{g.direction}</span></td>
                    <td>
                      <span
                        className={`badge ${
                          g.status === 'OPERATIONAL'
                            ? 'badge-available'
                            : g.status === 'LOCKED'
                              ? 'badge-maintenance'
                              : 'badge-fault'
                        }`}
                      >
                        {g.status}
                      </span>
                    </td>
                    <td className="mono">{g.barrier_cycles}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={g.status === 'LOCKED'}
                        onClick={() => handleGatePulse(g)}
                      >
                        Pulse Open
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
              <h2 className="panel-title">
                <Activity size={16} color="#10b981" />
                Live Telemetry & Gate Feed
              </h2>
              <div className="panel-sub">Recent arrivals, checkouts, EV events, and alerts</div>
            </div>
          </div>
          <div className="feed-list">
            {telemetry.slice(0, 14).map((ev) => (
              <div key={ev.id} className={`feed-item ${ev.severity}`}>
                <div>
                  <div style={{ fontWeight: 500 }}>{ev.message}</div>
                  <div style={{ fontSize: 11, color: '#64748b', marginTop: 2 }}>
                    <span className="mono">{ev.event_type}</span>
                    {ev.ticket_code ? ` · ${ev.ticket_code}` : ''}
                  </div>
                </div>
                <span className="mono" style={{ fontSize: 11, color: '#94a3b8', whiteSpace: 'nowrap' }}>
                  {formatTimeAgo(ev.created_at)}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Recent Active Vehicles Inside Facility</h2>
            <div className="panel-sub">Latest synthetic vehicle tags currently occupying multi-floor bays</div>
          </div>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Ticket</th>
                <th>Vehicle Tag</th>
                <th>Category</th>
                <th>Deck / Bay</th>
                <th>Entered</th>
                <th>EV Draw</th>
              </tr>
            </thead>
            <tbody>
              {activeTickets.slice(0, 8).map((t) => (
                <tr key={t.id}>
                  <td className="mono" style={{ color: '#38bdf8', fontWeight: 600 }}>{t.ticket_code}</td>
                  <td className="mono">{t.vehicle_tag}</td>
                  <td>{t.vehicle_category}</td>
                  <td className="mono">
                    {t.floor_code ?? '—'} · <strong>{t.slot_code ?? `#${t.slot_id}`}</strong>
                  </td>
                  <td>{formatTimeAgo(t.entry_time)}</td>
                  <td className="mono">{t.ev_kwh_consumed > 0 ? `${t.ev_kwh_consumed} kWh` : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
