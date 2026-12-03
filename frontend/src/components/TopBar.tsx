import React from 'react';
import { Flame, Pause, Play, RefreshCw, StepForward } from 'lucide-react';
import type { NavSection, SimulationStatusOut } from '../types/parking';

interface TopBarProps {
  activeSection: NavSection;
  facilityName: string;
  surgeActive: boolean;
  occupancyPct: number;
  simulation: SimulationStatusOut | null;
  onToggleSimulation: () => void;
  onStepSimulation: () => void;
  onRefresh: () => void;
  loading: boolean;
}

const SECTION_TITLES: Record<NavSection, string> = {
  dashboard: 'Facility Command Overview',
  floormap: 'Interactive Multi-Floor Blueprint',
  gates: 'Entry & Exit Gate Operations',
  reservations: 'Reservations & Facility Passes',
  ev: 'EV Charging & Power Load Balancer',
  pricing: 'Dynamic Pricing & Revenue Analytics',
  maintenance: 'Maintenance Work Orders & Telemetry',
};

export const TopBar: React.FC<TopBarProps> = ({
  activeSection,
  facilityName,
  surgeActive,
  occupancyPct,
  simulation,
  onToggleSimulation,
  onStepSimulation,
  onRefresh,
  loading,
}) => {
  return (
    <header className="topbar">
      <div className="topbar-title-group">
        <h1 className="topbar-title">{SECTION_TITLES[activeSection]}</h1>
        <span className="badge badge-occupied">{facilityName}</span>
        {surgeActive && (
          <span className="surge-pill">
            <Flame size={13} />
            Surge Pricing Active ({occupancyPct}%)
          </span>
        )}
      </div>

      <div className="topbar-actions">
        <div className="sim-cluster">
          <span className="sim-label">
            SIM {simulation?.running ? 'ON' : 'OFF'} · {simulation?.ticks_executed ?? 0} ticks
          </span>
          <button
            type="button"
            className={`btn btn-sm ${simulation?.running ? 'btn-amber' : 'btn-emerald'}`}
            onClick={onToggleSimulation}
            title="Start or pause live traffic simulator"
          >
            {simulation?.running ? <Pause size={13} /> : <Play size={13} />}
            {simulation?.running ? 'Pause' : 'Live Sim'}
          </button>
          <button
            type="button"
            className="btn btn-sm"
            onClick={onStepSimulation}
            title="Run one traffic & EV telemetry tick"
          >
            <StepForward size={13} />
            Tick
          </button>
        </div>

        <button type="button" className="btn btn-sm" onClick={onRefresh} disabled={loading}>
          <RefreshCw size={13} />
          Sync
        </button>
      </div>
    </header>
  );
};
