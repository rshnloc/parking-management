import React from 'react';
import {
  Activity,
  AlertTriangle,
  Building2,
  CalendarClock,
  DollarSign,
  LayoutDashboard,
  MapPin,
  Wrench,
  Zap,
} from 'lucide-react';
import type { FloorSummaryOut, NavSection } from '../types/parking';

interface SidebarProps {
  activeSection: NavSection;
  onSelectSection: (section: NavSection) => void;
  floors: FloorSummaryOut[];
  onJumpToFloor: (floorId: number) => void;
  wsConnected: boolean;
  openMaintenanceCount: number;
  activeEvCount: number;
}

export const Sidebar: React.FC<SidebarProps> = ({
  activeSection,
  onSelectSection,
  floors,
  onJumpToFloor,
  wsConnected,
  openMaintenanceCount,
  activeEvCount,
}) => {
  const navItems: Array<{
    id: NavSection;
    label: string;
    icon: React.ReactNode;
    badge?: string | number;
    warn?: boolean;
  }> = [
    { id: 'dashboard', label: 'Command Overview', icon: <LayoutDashboard size={17} /> },
    { id: 'floormap', label: 'Multi-Floor Map', icon: <Building2 size={17} />, badge: floors.length },
    { id: 'gates', label: 'Entry & Exit Gates', icon: <MapPin size={17} /> },
    { id: 'reservations', label: 'Reservations & Passes', icon: <CalendarClock size={17} /> },
    { id: 'ev', label: 'EV Charge Grid', icon: <Zap size={17} />, badge: activeEvCount },
    { id: 'pricing', label: 'Pricing & Analytics', icon: <DollarSign size={17} /> },
    {
      id: 'maintenance',
      label: 'Maintenance & Logs',
      icon: <Wrench size={17} />,
      badge: openMaintenanceCount || undefined,
      warn: openMaintenanceCount > 0,
    },
  ];

  return (
    <aside className="sidebar">
      <div className="brand-box">
        <div className="brand-logo">SP</div>
        <div>
          <div className="brand-title">StrataPark</div>
          <div className="brand-sub">Multi-Floor Operations</div>
        </div>
      </div>

      <div>
        <div className="nav-section-label">Control Modules</div>
        <nav className="nav-list">
          {navItems.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`nav-item ${activeSection === item.id ? 'active' : ''}`}
              onClick={() => onSelectSection(item.id)}
            >
              <span className="nav-item-left">
                {item.icon}
                <span>{item.label}</span>
              </span>
              {item.badge !== undefined && (
                <span className={`nav-badge ${item.warn ? 'warn' : ''}`}>{item.badge}</span>
              )}
            </button>
          ))}
        </nav>
      </div>

      <div>
        <div className="nav-section-label">Floor Quick-Jump</div>
        <div className="sidebar-floors">
          {floors.map((f) => (
            <button
              key={f.id}
              type="button"
              className="mini-floor-row"
              onClick={() => onJumpToFloor(f.id)}
              title={`${f.name}: ${f.available_slots} available`}
            >
              <span className="mini-floor-code">{f.code}</span>
              <span className="mini-bar-track">
                <span
                  className={`mini-bar-fill ${f.occupancy_pct >= 80 ? 'high' : ''}`}
                  style={{ width: `${Math.min(100, f.occupancy_pct)}%` }}
                />
              </span>
              <span className="mono" style={{ fontSize: 11, color: '#94a3b8', width: 38, textAlign: 'right' }}>
                {f.occupancy_pct}%
              </span>
            </button>
          ))}
        </div>
      </div>

      <div className="sidebar-footer">
        <div className="ws-status">
          <span className={`pulse-dot ${wsConnected ? '' : 'offline'}`} />
          <span>{wsConnected ? 'Live Telemetry Stream' : 'Polling Fallback'}</span>
        </div>
        <div style={{ color: '#64748b', marginTop: 4, display: 'flex', alignItems: 'center', gap: 5 }}>
          {openMaintenanceCount > 0 ? (
            <>
              <AlertTriangle size={12} color="#f59e0b" />
              <span>{openMaintenanceCount} active work order(s)</span>
            </>
          ) : (
            <>
              <Activity size={12} color="#10b981" />
              <span>All decks nominal</span>
            </>
          )}
        </div>
      </div>
    </aside>
  );
};
