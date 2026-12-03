import React, { useMemo, useState } from 'react';
import { ArrowUpDown, Fan, Lightbulb, Search, ShieldCheck, Zap } from 'lucide-react';
import { api } from '../api/client';
import type { FloorDetailOut, FloorSummaryOut, SlotOut, SlotStatus, SlotType } from '../types/parking';
import { SLOT_TYPE_SHORT } from '../utils/formatters';

interface FloorMapViewProps {
  floors: FloorSummaryOut[];
  selectedFloorId: number | null;
  floorDetail: FloorDetailOut | null;
  selectedSlot: SlotOut | null;
  onSelectFloor: (floorId: number) => void;
  onSelectSlot: (slot: SlotOut) => void;
  onFloorUpdated: (message: string) => void;
  onError: (message: string) => void;
}

export const FloorMapView: React.FC<FloorMapViewProps> = ({
  floors,
  selectedFloorId,
  floorDetail,
  selectedSlot,
  onSelectFloor,
  onSelectSlot,
  onFloorUpdated,
  onError,
}) => {
  const [statusFilter, setStatusFilter] = useState<SlotStatus | 'ALL'>('ALL');
  const [typeFilter, setTypeFilter] = useState<SlotType | 'ALL'>('ALL');
  const [searchTerm, setSearchTerm] = useState('');

  const handleEnvChange = async (
    patch: Partial<{ lighting_mode: string; ventilation_level: string; is_active: boolean }>,
  ) => {
    if (!floorDetail) return;
    try {
      await api.updateFloorEnvironment(floorDetail.id, patch);
      onFloorUpdated(`Updated ${floorDetail.code} deck environmental controls`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Failed to update floor controls');
    }
  };

  const normalizedSearch = searchTerm.trim().toUpperCase();

  const visibleZoneSlots = useMemo(() => {
    if (!floorDetail) return new Map<number, SlotOut[]>();
    const map = new Map<number, SlotOut[]>();
    for (const z of floorDetail.zones) {
      const filtered = z.slots.filter((s) => {
        if (statusFilter !== 'ALL' && s.status !== statusFilter) return false;
        if (typeFilter !== 'ALL' && s.slot_type !== typeFilter) return false;
        if (normalizedSearch) {
          const hitCode = s.slot_code.toUpperCase().includes(normalizedSearch);
          const hitTag = s.active_ticket?.vehicle_tag.toUpperCase().includes(normalizedSearch);
          const hitTicket = s.active_ticket?.ticket_code.toUpperCase().includes(normalizedSearch);
          if (!hitCode && !hitTag && !hitTicket) return false;
        }
        return true;
      });
      map.set(z.id, filtered);
    }
    return map;
  }, [floorDetail, statusFilter, typeFilter, normalizedSearch]);

  return (
    <div className="stack-gap">
      {/* Floor Tabs */}
      <div className="floor-tabs">
        {floors.map((f) => (
          <button
            key={f.id}
            type="button"
            className={`floor-tab ${selectedFloorId === f.id ? 'active' : ''}`}
            onClick={() => onSelectFloor(f.id)}
          >
            <span className="floor-tab-code">{f.code}</span>
            <div style={{ textAlign: 'left' }}>
              <div style={{ fontSize: 12.5, fontWeight: 600 }}>{f.name}</div>
              <div className="mono" style={{ fontSize: 11, color: '#94a3b8' }}>
                {f.available_slots} free / {f.total_slots} ({f.occupancy_pct}%)
              </div>
            </div>
          </button>
        ))}
      </div>

      {floorDetail && (
        <>
          {/* Deck Telemetry & Environment Strip */}
          <div className="panel" style={{ padding: 14 }}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                flexWrap: 'wrap',
                gap: 14,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 18, flexWrap: 'wrap', fontSize: 12.5 }}>
                <span>
                  <ArrowUpDown size={14} style={{ verticalAlign: 'middle', marginRight: 5 }} color="#38bdf8" />
                  Clearance: <strong className="mono">{floorDetail.height_clearance_cm} cm</strong>
                </span>
                <span>
                  Elevators: <strong className="mono">{floorDetail.elevator_count} cores</strong>
                </span>
                <span>
                  Ramp: <strong className="mono">{floorDetail.ramp_access}</strong>
                </span>
                <span>
                  <Zap size={14} style={{ verticalAlign: 'middle', marginRight: 4 }} color="#38bdf8" />
                  EV Power: <strong className="mono">{floorDetail.ev_power_used_kw} / {floorDetail.ev_power_budget_kw} kW</strong>
                </span>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12 }}>
                  <Lightbulb size={14} color="#fbbf24" />
                  <select
                    className="select"
                    style={{ width: 'auto', padding: '5px 8px' }}
                    value={floorDetail.lighting_mode}
                    onChange={(e) => handleEnvChange({ lighting_mode: e.target.value })}
                  >
                    <option value="AUTO_ECO">Lighting: Auto Eco</option>
                    <option value="FULL">Lighting: Full</option>
                    <option value="DIM">Lighting: Dim</option>
                  </select>
                </label>

                <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12 }}>
                  <Fan size={14} color="#34d399" />
                  <select
                    className="select"
                    style={{ width: 'auto', padding: '5px 8px' }}
                    value={floorDetail.ventilation_level}
                    onChange={(e) => handleEnvChange({ ventilation_level: e.target.value })}
                  >
                    <option value="NORMAL">Vent: Normal</option>
                    <option value="BOOST">Vent: Boost</option>
                    <option value="ECO">Vent: Eco</option>
                  </select>
                </label>

                <button
                  type="button"
                  className={`btn btn-sm ${floorDetail.is_active ? 'btn-emerald' : 'btn-rose'}`}
                  onClick={() => handleEnvChange({ is_active: !floorDetail.is_active })}
                >
                  <ShieldCheck size={14} />
                  {floorDetail.is_active ? 'Deck Open' : 'Deck Closed'}
                </button>
              </div>
            </div>
          </div>

          {/* Filter & Legend Toolbar */}
          <div className="panel" style={{ padding: 12 }}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                flexWrap: 'wrap',
                gap: 12,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                <div style={{ position: 'relative', width: 220 }}>
                  <Search
                    size={14}
                    style={{ position: 'absolute', left: 10, top: 10, color: '#64748b' }}
                  />
                  <input
                    className="input"
                    style={{ paddingLeft: 30 }}
                    placeholder="Find bay, TAG-..., TKT-..."
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                  />
                </div>

                <select
                  className="select"
                  style={{ width: 155 }}
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value as SlotStatus | 'ALL')}
                >
                  <option value="ALL">All Statuses</option>
                  <option value="AVAILABLE">Available</option>
                  <option value="OCCUPIED">Occupied</option>
                  <option value="RESERVED">Reserved</option>
                  <option value="MAINTENANCE">Maintenance</option>
                  <option value="FAULT">Sensor Fault</option>
                </select>

                <select
                  className="select"
                  style={{ width: 155 }}
                  value={typeFilter}
                  onChange={(e) => setTypeFilter(e.target.value as SlotType | 'ALL')}
                >
                  <option value="ALL">All Bay Types</option>
                  <option value="STANDARD">Standard</option>
                  <option value="COMPACT">Compact</option>
                  <option value="LARGE">Large / SUV</option>
                  <option value="EV_CHARGING">EV Charging</option>
                  <option value="ACCESSIBLE">Accessible</option>
                  <option value="MOTORCYCLE">Two-Wheeler</option>
                </select>
              </div>

              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <span className="badge badge-available">Available</span>
                <span className="badge badge-occupied">Occupied</span>
                <span className="badge badge-reserved">Reserved</span>
                <span className="badge badge-maintenance">Maint</span>
                <span className="badge badge-fault">Fault</span>
              </div>
            </div>
          </div>

          {/* Zones Blueprint */}
          {floorDetail.zones.map((zone) => {
            const slots = visibleZoneSlots.get(zone.id) ?? [];
            return (
              <div key={zone.id} className="zone-blueprint">
                <div className="zone-header">
                  <div>
                    <span className="mono" style={{ fontWeight: 800, color: '#38bdf8', marginRight: 8 }}>
                      ZONE {zone.code}
                    </span>
                    <strong style={{ fontSize: 15 }}>{zone.name}</strong>
                    <span style={{ marginLeft: 10, fontSize: 12, color: '#64748b' }}>
                      {zone.category} · Rate ×{zone.base_hourly_multiplier.toFixed(2)}
                    </span>
                  </div>
                  <div className="mono" style={{ fontSize: 12, color: '#94a3b8' }}>
                    {zone.available_slots} free · {zone.occupied_slots} occ · {zone.reserved_slots} res · Elev Score {zone.elevator_proximity_score}
                  </div>
                </div>

                <div className="drive-lane">
                  <span>▲ ELEVATOR CORE & PEDESTRIAN WALKWAY</span>
                  <span>RAMP ACCESS: {floorDetail.ramp_access} ▶</span>
                </div>

                {slots.length === 0 ? (
                  <div style={{ padding: 18, textAlign: 'center', color: '#64748b', fontSize: 13 }}>
                    No bays match active filter in Zone {zone.code}.
                  </div>
                ) : (
                  <div
                    className="slot-grid"
                    style={{
                      gridTemplateColumns: `repeat(${Math.min(6, zone.grid_cols)}, minmax(105px, 1fr))`,
                    }}
                  >
                    {slots.map((slot) => (
                      <button
                        key={slot.id}
                        type="button"
                        className={`slot-tile ${slot.status} ${selectedSlot?.id === slot.id ? 'selected' : ''}`}
                        onClick={() => onSelectSlot(slot)}
                      >
                        <div className="slot-top">
                          <span>{slot.slot_code}</span>
                          <span className="slot-type-pill">{SLOT_TYPE_SHORT[slot.slot_type]}</span>
                        </div>
                        <div className="slot-mid">
                          {slot.active_ticket
                            ? slot.active_ticket.vehicle_tag
                            : slot.status === 'RESERVED'
                              ? 'Held Booking'
                              : slot.status === 'AVAILABLE'
                                ? `${slot.distance_to_elevator_m}m elev`
                                : slot.status}
                        </div>
                        <div className="slot-bottom">
                          <span>{slot.sensor_online ? `${slot.sensor_health}%` : 'NO SIG'}</span>
                          {slot.charger && (
                            <span style={{ color: slot.charger.status === 'CHARGING' ? '#38bdf8' : '#94a3b8', display: 'inline-flex', alignItems: 'center', gap: 2 }}>
                              <Zap size={10} />
                              {slot.charger.status === 'CHARGING' || slot.charger.status === 'THROTTLED'
                                ? `${slot.charger.current_soc_pct}%`
                                : `${slot.charger.max_power_kw}kW`}
                            </span>
                          )}
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </>
      )}
    </div>
  );
};
