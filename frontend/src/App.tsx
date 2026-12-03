import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api } from './api/client';
import { Sidebar } from './components/Sidebar';
import { SlotInspectorDrawer } from './components/SlotInspectorDrawer';
import { TopBar } from './components/TopBar';
import type {
  AnalyticsDashboardOut,
  EVChargerOut,
  EVFloorLoadOut,
  FloorDetailOut,
  FloorSummaryOut,
  GateOut,
  MaintenanceOut,
  NavSection,
  ParkingPassOut,
  PricingRuleOut,
  ReservationOut,
  SimulationStatusOut,
  SlotOut,
  TelemetryEventOut,
  TicketOut,
} from './types/parking';
import { DashboardView } from './views/DashboardView';
import { EVManagementView } from './views/EVManagementView';
import { FloorMapView } from './views/FloorMapView';
import { GateKioskView } from './views/GateKioskView';
import { MaintenanceTelemetryView } from './views/MaintenanceTelemetryView';
import { PricingAnalyticsView } from './views/PricingAnalyticsView';
import { ReservationsPassesView } from './views/ReservationsPassesView';

interface ToastMessage {
  id: number;
  kind: 'success' | 'error';
  text: string;
}

export const App: React.FC = () => {
  const [activeSection, setActiveSection] = useState<NavSection>('dashboard');
  const [floors, setFloors] = useState<FloorSummaryOut[]>([]);
  const [selectedFloorId, setSelectedFloorId] = useState<number | null>(null);
  const [floorDetail, setFloorDetail] = useState<FloorDetailOut | null>(null);
  const [allSlots, setAllSlots] = useState<SlotOut[]>([]);
  const [selectedSlot, setSelectedSlot] = useState<SlotOut | null>(null);

  const [dashboard, setDashboard] = useState<AnalyticsDashboardOut | null>(null);
  const [gates, setGates] = useState<GateOut[]>([]);
  const [activeTickets, setActiveTickets] = useState<TicketOut[]>([]);
  const [reservations, setReservations] = useState<ReservationOut[]>([]);
  const [passes, setPasses] = useState<ParkingPassOut[]>([]);
  const [evChargers, setEvChargers] = useState<EVChargerOut[]>([]);
  const [evLoads, setEvLoads] = useState<EVFloorLoadOut[]>([]);
  const [pricingRules, setPricingRules] = useState<PricingRuleOut[]>([]);
  const [workOrders, setWorkOrders] = useState<MaintenanceOut[]>([]);
  const [telemetry, setTelemetry] = useState<TelemetryEventOut[]>([]);
  const [simulation, setSimulation] = useState<SimulationStatusOut | null>(null);

  const [loading, setLoading] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const toastCounter = useRef(1);
  const selectedFloorRef = useRef<number | null>(null);
  selectedFloorRef.current = selectedFloorId;

  const pushToast = useCallback((kind: 'success' | 'error', text: string) => {
    const id = toastCounter.current++;
    setToasts((prev) => [...prev.slice(-3), { id, kind, text }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  const loadFloorDetail = useCallback(async (fid: number) => {
    try {
      const detail = await api.getFloorDetail(fid);
      setFloorDetail(detail);
    } catch {
      // ignore transient fetch errors
    }
  }, []);

  const refreshAll = useCallback(
    async (silent = false) => {
      if (!silent) setLoading(true);
      try {
        const [
          floorsData,
          dashData,
          gatesData,
          ticketsData,
          resData,
          passData,
          chargersData,
          loadsData,
          rulesData,
          maintData,
          telData,
          simData,
          slotsData,
        ] = await Promise.all([
          api.getFloors(),
          api.getDashboard(),
          api.getGates(),
          api.getTickets({ status: 'ACTIVE', limit: 150 }),
          api.getReservations(),
          api.getPasses(),
          api.getEvChargers(),
          api.getEvLoads(),
          api.getPricingRules(),
          api.getMaintenance(),
          api.getTelemetry(60),
          api.getSimulationStatus(),
          api.getSlots(),
        ]);

        setFloors(floorsData);
        setDashboard(dashData);
        setGates(gatesData);
        setActiveTickets(ticketsData);
        setReservations(resData);
        setPasses(passData);
        setEvChargers(chargersData);
        setEvLoads(loadsData);
        setPricingRules(rulesData);
        setWorkOrders(maintData);
        setTelemetry(telData);
        setSimulation(simData);
        setAllSlots(slotsData);

        const targetFloorId = selectedFloorRef.current ?? floorsData[2]?.id ?? floorsData[0]?.id ?? null;
        if (targetFloorId !== null) {
          if (selectedFloorRef.current === null) {
            setSelectedFloorId(targetFloorId);
          }
          await loadFloorDetail(targetFloorId);
        }
      } catch (err) {
        if (!silent) {
          pushToast('error', err instanceof Error ? err.message : 'Failed to sync facility state');
        }
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [loadFloorDetail, pushToast],
  );

  useEffect(() => {
    void refreshAll(false);
  }, [refreshAll]);

  useEffect(() => {
    if (selectedFloorId !== null) {
      void loadFloorDetail(selectedFloorId);
    }
  }, [selectedFloorId, loadFloorDetail]);

  // WebSocket live event stream with automatic reconnect + periodic fallback
  useEffect(() => {
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let alive = true;

    const connect = () => {
      if (!alive) return;
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const wsUrl = `${protocol}//${window.location.host}/ws/live`;
      ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        if (alive) setWsConnected(true);
      };

      ws.onmessage = (evt) => {
        try {
          const parsed = JSON.parse(evt.data);
          if (parsed?.event_type && parsed.event_type !== 'PONG') {
            void refreshAll(true);
          }
        } catch {
          // ignore malformed frames
        }
      };

      ws.onclose = () => {
        if (!alive) return;
        setWsConnected(false);
        reconnectTimer = window.setTimeout(connect, 4000);
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();
    const pollId = window.setInterval(() => {
      void refreshAll(true);
    }, 10000);

    return () => {
      alive = false;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      window.clearInterval(pollId);
      ws?.close();
    };
  }, [refreshAll]);

  const handleActionSuccess = async (message: string) => {
    pushToast('success', message);
    await refreshAll(true);
  };

  const handleActionError = (message: string) => {
    pushToast('error', message);
  };

  const handleToggleSimulation = async () => {
    try {
      const next = simulation?.running
        ? await api.stopSimulation()
        : await api.startSimulation();
      setSimulation(next);
      pushToast('success', next.running ? 'Live traffic simulator started' : 'Live traffic simulator paused');
    } catch (err) {
      pushToast('error', err instanceof Error ? err.message : 'Simulator toggle failed');
    }
  };

  const handleStepSimulation = async () => {
    try {
      const res = await api.tickSimulation();
      setSimulation(res.status);
      await refreshAll(true);
      pushToast(
        'success',
        res.tick.actions.length > 0
          ? `Sim tick: ${res.tick.actions.join(', ')}`
          : `Sim tick #${res.status.ticks_executed} completed`,
      );
    } catch (err) {
      pushToast('error', err instanceof Error ? err.message : 'Simulation tick failed');
    }
  };

  const handleJumpToFloor = (floorId: number) => {
    setSelectedFloorId(floorId);
    setActiveSection('floormap');
  };

  const availableSlots = useMemo(
    () => allSlots.filter((s) => s.status === 'AVAILABLE'),
    [allSlots],
  );

  const selectedFloorSummary = useMemo(
    () => floors.find((f) => f.id === selectedSlot?.floor_id) ?? null,
    [floors, selectedSlot],
  );

  return (
    <div className="app-shell">
      <Sidebar
        activeSection={activeSection}
        onSelectSection={setActiveSection}
        floors={floors}
        onJumpToFloor={handleJumpToFloor}
        wsConnected={wsConnected}
        openMaintenanceCount={dashboard?.open_maintenance_count ?? 0}
        activeEvCount={dashboard?.ev_chargers_active ?? 0}
      />

      <div className="main-column">
        <TopBar
          activeSection={activeSection}
          facilityName={dashboard?.facility_name ?? 'StrataPark Central Hub'}
          surgeActive={dashboard?.surge_active ?? false}
          occupancyPct={dashboard?.occupancy_pct ?? 0}
          simulation={simulation}
          onToggleSimulation={handleToggleSimulation}
          onStepSimulation={handleStepSimulation}
          onRefresh={() => void refreshAll(false)}
          loading={loading}
        />

        <main className="content-scroll">
          {activeSection === 'dashboard' && (
            <DashboardView
              dashboard={dashboard}
              gates={gates}
              telemetry={telemetry}
              activeTickets={activeTickets}
              onSelectFloor={handleJumpToFloor}
              onActionSuccess={(m) => void handleActionSuccess(m)}
              onActionError={handleActionError}
            />
          )}

          {activeSection === 'floormap' && (
            <FloorMapView
              floors={floors}
              selectedFloorId={selectedFloorId}
              floorDetail={floorDetail}
              selectedSlot={selectedSlot}
              onSelectFloor={setSelectedFloorId}
              onSelectSlot={setSelectedSlot}
              onFloorUpdated={(m) => void handleActionSuccess(m)}
              onError={handleActionError}
            />
          )}

          {activeSection === 'gates' && (
            <GateKioskView
              floors={floors}
              gates={gates}
              activeTickets={activeTickets}
              onCompleted={(m) => void handleActionSuccess(m)}
              onError={handleActionError}
            />
          )}

          {activeSection === 'reservations' && (
            <ReservationsPassesView
              floors={floors}
              reservations={reservations}
              passes={passes}
              onUpdated={(m) => void handleActionSuccess(m)}
              onError={handleActionError}
            />
          )}

          {activeSection === 'ev' && (
            <EVManagementView
              chargers={evChargers}
              floorLoads={evLoads}
              onUpdated={(m) => void handleActionSuccess(m)}
              onError={handleActionError}
            />
          )}

          {activeSection === 'pricing' && (
            <PricingAnalyticsView
              rules={pricingRules}
              dashboard={dashboard}
              onUpdated={(m) => void handleActionSuccess(m)}
              onError={handleActionError}
            />
          )}

          {activeSection === 'maintenance' && (
            <MaintenanceTelemetryView
              floors={floors}
              slots={allSlots}
              workOrders={workOrders}
              telemetry={telemetry}
              onUpdated={(m) => void handleActionSuccess(m)}
              onError={handleActionError}
            />
          )}
        </main>
      </div>

      <SlotInspectorDrawer
        slot={selectedSlot}
        floor={selectedFloorSummary}
        availableSlots={availableSlots}
        onClose={() => setSelectedSlot(null)}
        onChanged={(m) => void handleActionSuccess(m)}
        onError={handleActionError}
      />

      {toasts.length > 0 && (
        <div className="toast-stack">
          {toasts.map((t) => (
            <div key={t.id} className={`toast ${t.kind}`}>
              {t.text}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default App;
