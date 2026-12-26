import { useEffect, useState } from "react";
import { api, qs, usePoll } from "../api";

interface Rate {
  contacted: number;
  rescued: number;
}

export interface MetricsData {
  conversations: number;
  contacted: number;
  engaged: number;
  resolved: number;
  rescued: number;
  rescued_pct: number;
  rto_confirmed: number;
  opted_out: number;
  handed_off: number;
  needs_attention: number;
  median_minutes_to_resolve: number | null;
  llm_cost_inr: number;
  cost_per_rescue_inr: number | null;
  by_state: Record<string, number>;
  by_outcome: Record<string, number>;
  by_reason: Record<string, Rate>;
  by_language: Record<string, Rate>;
  tms_writes: Record<string, number>;
}

export default function Metrics() {
  const [brand, setBrand] = useState("");
  const [hours, setHours] = useState("");
  const [brands, setBrands] = useState<string[]>([]);
  useEffect(() => {
    api<{ brands: string[] }>("/api/ops/filters").then((f) => setBrands(f.brands)).catch(() => {});
  }, []);
  const { data: m, error } = usePoll(() => api<MetricsData>("/api/ops/metrics" + qs({ brand, hours })), 10000, [brand, hours]);

  return (
    <div>
      <section className="toolbar">
        <h2>Metrics</h2>
        <select value={brand} onChange={(e) => setBrand(e.target.value)} aria-label="Brand">
          <option value="">All brands</option>
          {brands.map((b) => <option key={b}>{b}</option>)}
        </select>
        <select value={hours} onChange={(e) => setHours(e.target.value)} aria-label="Time window">
          <option value="">All time</option>
          <option value="24">Last 24 h</option>
          <option value="168">Last 7 days</option>
        </select>
      </section>
      {error && <p className="error">{error}</p>}
      {m && (
        <>
          <section className="stats">
            <Stat label="Contacted" value={m.contacted} hint="customers we messaged" />
            <Stat label="Engaged" value={m.engaged} hint="replied at least once" />
            <Stat label="Resolved" value={m.resolved} hint="outcome confirmed" />
            <Stat label="Rescued" value={`${m.rescued_pct}%`} hint={`${m.rescued} re-attempt / address / prepaid written to TMS`} />
            <Stat label="Median time to resolve" value={m.median_minutes_to_resolve == null ? "–" : `${m.median_minutes_to_resolve} min`} />
            <Stat label="₹ per rescue" value={m.cost_per_rescue_inr == null ? "–" : `₹${m.cost_per_rescue_inr}`} hint={`LLM total ₹${m.llm_cost_inr}`} />
            <Stat label="RTO confirmed" value={m.rto_confirmed} />
            <Stat label="Opted out" value={m.opted_out} />
            <Stat label="Handed to ops" value={m.handed_off} />
          </section>
          <div className="grid4">
            <Breakdown title="By state" data={m.by_state} />
            <Breakdown title="By outcome" data={m.by_outcome} />
            <RateBreakdown title="Rescued by reason" data={m.by_reason} />
            <RateBreakdown title="Rescued by language" data={m.by_language} />
            <Breakdown title="TMS writes" data={m.tms_writes} />
          </div>
        </>
      )}
    </div>
  );
}

export function Stat({ label, value, hint, warn }: { label: string; value: string | number; hint?: string; warn?: boolean }) {
  return (
    <div className={`stat ${warn ? "warn" : ""}`}>
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
      {hint && <div className="muted small">{hint}</div>}
    </div>
  );
}

function Breakdown({ title, data }: { title: string; data: Record<string, number> }) {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...entries.map((e) => e[1]));
  return (
    <section className="card">
      <h3>{title}</h3>
      {entries.length === 0 && <p className="muted small">No data.</p>}
      {entries.map(([k, v]) => (
        <div key={k} className="bar-row">
          <span className="bar-label">{k}</span>
          <span className="bar"><span style={{ width: `${(100 * v) / max}%` }} /></span>
          <span className="bar-value">{v}</span>
        </div>
      ))}
    </section>
  );
}

// Rescue rate per group: the bar is rescued / contacted.
function RateBreakdown({ title, data }: { title: string; data: Record<string, Rate> }) {
  const entries = Object.entries(data).sort((a, b) => b[1].contacted - a[1].contacted);
  return (
    <section className="card">
      <h3>{title}</h3>
      {entries.length === 0 && <p className="muted small">No data.</p>}
      {entries.map(([k, r]) => {
        const pct = r.contacted ? Math.round((100 * r.rescued) / r.contacted) : 0;
        return (
          <div key={k} className="bar-row" title={`${r.rescued} rescued of ${r.contacted} contacted`}>
            <span className="bar-label">{k}</span>
            <span className="bar"><span style={{ width: `${pct}%` }} /></span>
            <span className="bar-value">{r.rescued}/{r.contacted} · {pct}%</span>
          </div>
        );
      })}
    </section>
  );
}
