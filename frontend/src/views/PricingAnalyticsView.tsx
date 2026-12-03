import React, { useState } from 'react';
import { BarChart3, Calculator, Save, Sliders } from 'lucide-react';
import { api } from '../api/client';
import { RevenueBarChart } from '../components/Charts';
import type {
  AnalyticsDashboardOut,
  FeeBreakdown,
  PricingRuleOut,
  VehicleCategory,
} from '../types/parking';
import { formatCurrency } from '../utils/formatters';

interface PricingAnalyticsViewProps {
  rules: PricingRuleOut[];
  dashboard: AnalyticsDashboardOut | null;
  onUpdated: (message: string) => void;
  onError: (message: string) => void;
}

export const PricingAnalyticsView: React.FC<PricingAnalyticsViewProps> = ({
  rules,
  dashboard,
  onUpdated,
  onError,
}) => {
  const [edits, setEdits] = useState<Record<string, Partial<PricingRuleOut>>>({});
  const [savingCat, setSavingCat] = useState<string | null>(null);

  // Fee Simulator State
  const [simCat, setSimCat] = useState<VehicleCategory>('EV');
  const [simMins, setSimMins] = useState<number>(135);
  const [simKwh, setSimKwh] = useState<number>(18.5);
  const [simZoneMult, setSimZoneMult] = useState<number>(1.0);
  const [simDiscount, setSimDiscount] = useState<number>(0);
  const [simPeak, setSimPeak] = useState(true);
  const [simSurge, setSimSurge] = useState(false);
  const [simWeekend, setSimWeekend] = useState(false);
  const [estimate, setEstimate] = useState<FeeBreakdown | null>(null);

  const patchLocal = (cat: VehicleCategory, field: keyof PricingRuleOut, val: number | boolean) => {
    setEdits((prev) => ({
      ...prev,
      [cat]: { ...(prev[cat] || {}), [field]: val },
    }));
  };

  const handleSaveRule = async (rule: PricingRuleOut) => {
    const patch = edits[rule.vehicle_category];
    if (!patch) return;
    setSavingCat(rule.vehicle_category);
    try {
      await api.updatePricingRule(rule.vehicle_category, patch);
      setEdits((prev) => {
        const next = { ...prev };
        delete next[rule.vehicle_category];
        return next;
      });
      onUpdated(`Saved tariff rule for ${rule.vehicle_category}`);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Failed to save pricing rule');
    } finally {
      setSavingCat(null);
    }
  };

  const handleEstimate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.estimateFee({
        vehicle_category: simCat,
        duration_minutes: simMins,
        ev_kwh_consumed: simKwh,
        zone_multiplier: simZoneMult,
        discount_pct: simDiscount,
        simulate_peak: simPeak,
        simulate_surge: simSurge,
        simulate_weekend: simWeekend,
      });
      setEstimate(res);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Estimation failed');
    }
  };

  return (
    <div className="stack-gap">
      {/* Dynamic Tariff Matrix */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">
              <Sliders size={17} color="#38bdf8" />
              Dynamic Multi-Tier Tariff Rules
            </h2>
            <div className="panel-sub">
              Adjust base hourly rates, daily caps, grace periods, peak/surge multipliers, and EV kWh tariffs
            </div>
          </div>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Category</th>
                <th>Hourly ($)</th>
                <th>Daily Max ($)</th>
                <th>Grace (m)</th>
                <th>Peak ×</th>
                <th>Surge ×</th>
                <th>EV $/kWh</th>
                <th>Save</th>
              </tr>
            </thead>
            <tbody>
              {rules.map((r) => {
                const draft = edits[r.vehicle_category] || {};
                const dirty = Object.keys(draft).length > 0;
                return (
                  <tr key={r.id}>
                    <td>
                      <div className="mono" style={{ fontWeight: 700 }}>{r.vehicle_category}</div>
                      <div style={{ fontSize: 11, color: '#64748b' }}>{r.name}</div>
                    </td>
                    <td style={{ width: 95 }}>
                      <input
                        type="number"
                        step="0.25"
                        className="input mono"
                        value={draft.hourly_rate ?? r.hourly_rate}
                        onChange={(e) => patchLocal(r.vehicle_category, 'hourly_rate', Number(e.target.value))}
                      />
                    </td>
                    <td style={{ width: 95 }}>
                      <input
                        type="number"
                        step="1"
                        className="input mono"
                        value={draft.daily_max ?? r.daily_max}
                        onChange={(e) => patchLocal(r.vehicle_category, 'daily_max', Number(e.target.value))}
                      />
                    </td>
                    <td style={{ width: 85 }}>
                      <input
                        type="number"
                        className="input mono"
                        value={draft.grace_minutes ?? r.grace_minutes}
                        onChange={(e) => patchLocal(r.vehicle_category, 'grace_minutes', Number(e.target.value))}
                      />
                    </td>
                    <td style={{ width: 85 }}>
                      <input
                        type="number"
                        step="0.05"
                        className="input mono"
                        value={draft.peak_multiplier ?? r.peak_multiplier}
                        onChange={(e) => patchLocal(r.vehicle_category, 'peak_multiplier', Number(e.target.value))}
                      />
                    </td>
                    <td style={{ width: 85 }}>
                      <input
                        type="number"
                        step="0.05"
                        className="input mono"
                        value={draft.surge_multiplier ?? r.surge_multiplier}
                        onChange={(e) => patchLocal(r.vehicle_category, 'surge_multiplier', Number(e.target.value))}
                      />
                    </td>
                    <td style={{ width: 90 }}>
                      <input
                        type="number"
                        step="0.02"
                        className="input mono"
                        value={draft.ev_kwh_rate ?? r.ev_kwh_rate}
                        onChange={(e) => patchLocal(r.vehicle_category, 'ev_kwh_rate', Number(e.target.value))}
                      />
                    </td>
                    <td>
                      <button
                        type="button"
                        className={`btn btn-sm ${dirty ? 'btn-primary' : ''}`}
                        disabled={!dirty || savingCat === r.vehicle_category}
                        onClick={() => handleSaveRule(r)}
                      >
                        <Save size={13} />
                        Save
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      <div className="grid-2">
        {/* Fee Estimator Sandbox */}
        <div className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">
                <Calculator size={17} color="#10b981" />
                Tariff Simulator & Fee Estimator
              </h2>
              <div className="panel-sub">Test pricing edge cases (grace period, surge, EV energy, daily cap)</div>
            </div>
          </div>
          <form onSubmit={handleEstimate} className="stack-gap" style={{ gap: 12 }}>
            <div className="form-grid">
              <div className="form-field">
                <label className="form-label">Vehicle Category</label>
                <select
                  className="select"
                  value={simCat}
                  onChange={(e) => setSimCat(e.target.value as VehicleCategory)}
                >
                  <option value="MOTORCYCLE">Motorcycle</option>
                  <option value="COMPACT">Compact</option>
                  <option value="SEDAN">Sedan</option>
                  <option value="SUV">SUV</option>
                  <option value="VAN">Van</option>
                  <option value="EV">EV</option>
                  <option value="ACCESSIBLE">Accessible</option>
                </select>
              </div>
              <div className="form-field">
                <label className="form-label">Stay Duration (Minutes)</label>
                <input
                  type="number"
                  min={1}
                  className="input mono"
                  value={simMins}
                  onChange={(e) => setSimMins(Number(e.target.value))}
                />
              </div>
              <div className="form-field">
                <label className="form-label">EV Energy (kWh)</label>
                <input
                  type="number"
                  step="0.5"
                  min={0}
                  className="input mono"
                  value={simKwh}
                  onChange={(e) => setSimKwh(Number(e.target.value))}
                />
              </div>
              <div className="form-field">
                <label className="form-label">Pass Discount (%)</label>
                <input
                  type="number"
                  min={0}
                  max={60}
                  className="input mono"
                  value={simDiscount}
                  onChange={(e) => setSimDiscount(Number(e.target.value))}
                />
              </div>
            </div>

            <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap' }}>
              <label className="checkbox-row">
                <input type="checkbox" checked={simPeak} onChange={(e) => setSimPeak(e.target.checked)} />
                Peak Hours
              </label>
              <label className="checkbox-row">
                <input type="checkbox" checked={simSurge} onChange={(e) => setSimSurge(e.target.checked)} />
                80%+ Surge
              </label>
              <label className="checkbox-row">
                <input type="checkbox" checked={simWeekend} onChange={(e) => setSimWeekend(e.target.checked)} />
                Weekend Rate
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12.5 }}>
                Zone ×
                <input
                  type="number"
                  step="0.05"
                  min={0.5}
                  max={2.0}
                  className="input mono"
                  style={{ width: 68, padding: '4px 6px' }}
                  value={simZoneMult}
                  onChange={(e) => setSimZoneMult(Number(e.target.value))}
                />
              </label>
            </div>

            <button type="submit" className="btn btn-primary">
              Calculate Itemized Quote
            </button>
          </form>

          {estimate && (
            <div
              style={{
                marginTop: 14,
                padding: 14,
                borderRadius: 10,
                background: 'var(--bg-elevated)',
                border: '1px solid var(--border-strong)',
                fontSize: 13,
                display: 'flex',
                flexDirection: 'column',
                gap: 5,
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span>Billed Hours ({estimate.grace_applied ? 'Grace Free' : `${estimate.billable_hours}h`})</span>
                <span className="mono">{formatCurrency(estimate.base_fee)}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span>Peak & Surge Multipliers</span>
                <span className="mono">{formatCurrency(estimate.surge_fee)}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span>EV Energy ({estimate.ev_kwh_consumed} kWh)</span>
                <span className="mono">{formatCurrency(estimate.ev_energy_fee)}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: '#34d399' }}>
                <span>Pass Discount {estimate.daily_cap_applied ? '(Daily Cap Applied)' : ''}</span>
                <span className="mono">-{formatCurrency(estimate.discount_amount)}</span>
              </div>
              <div
                style={{
                  borderTop: '1px solid var(--border-subtle)',
                  paddingTop: 6,
                  marginTop: 4,
                  display: 'flex',
                  justifyContent: 'space-between',
                  fontWeight: 700,
                  fontSize: 16,
                }}
              >
                <span>Estimated Total</span>
                <span className="mono" style={{ color: '#38bdf8' }}>{formatCurrency(estimate.total_fee)}</span>
              </div>
            </div>
          )}
        </div>

        {/* Revenue Breakdown */}
        <div className="panel">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">
                <BarChart3 size={17} color="#a78bfa" />
                Revenue by Vehicle Category
              </h2>
              <div className="panel-sub">
                Cumulative settled receipts: {formatCurrency(dashboard?.today_revenue ?? 0)}
              </div>
            </div>
          </div>
          <RevenueBarChart data={dashboard?.revenue_by_category ?? {}} />
        </div>
      </div>
    </div>
  );
};
