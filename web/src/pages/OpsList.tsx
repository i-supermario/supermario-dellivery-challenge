import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, qs, timeAgo, usePoll } from "../api";
import type { MetricsData } from "./Metrics";

interface Row {
  id: string;
  awb: string;
  brand: string;
  reason_code: string;
  state: string;
  mode: string;
  language: string;
  needs_attention: boolean;
  attention_reason: string | null;
  outcome: string | null;
  last_message: string;
  last_activity_at: string | null;
}
interface Filters {
  brands: string[];
  reasons: string[];
  languages: string[];
  states: string[];
}

const FILTER_KEYS = ["state", "reason", "brand", "language", "mode", "attention", "q"] as const;

export default function OpsList() {
  const [params, setParams] = useSearchParams();
  const [filters, setFilters] = useState<Filters | null>(null);
  const [simulateEnabled, setSimulateEnabled] = useState(false);
  const page = Number(params.get("page") || 1);
  const query = Object.fromEntries(FILTER_KEYS.map((k) => [k, params.get(k) ?? ""]));

  useEffect(() => {
    api<Filters>("/api/ops/filters").then(setFilters).catch(() => {});
    api<{ simulate_enabled: boolean }>("/api/config").then((c) => setSimulateEnabled(c.simulate_enabled)).catch(() => {});
  }, []);

  const list = usePoll(
    () => api<{ items: Row[]; total: number; page_size: number }>("/api/ops/conversations" + qs({ ...query, page })),
    5000,
    [params.toString()],
  );
  const metrics = usePoll(() => api<MetricsData>("/api/ops/metrics"), 10000, []);

  function setFilter(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    next.delete("page");
    setParams(next);
  }

  const m = metrics.data;
  const totalPages = list.data ? Math.max(1, Math.ceil(list.data.total / list.data.page_size)) : 1;

  return (
    <div>
      {m && (
        <section className="stats">
          <Stat label="Contacted" value={m.contacted} />
          <Stat label="Resolved" value={m.resolved} />
          <Stat label="Rescued" value={`${m.rescued_pct}%`} hint={`${m.rescued} shipments`} />
          <Stat label="Median time to resolve" value={m.median_minutes_to_resolve == null ? "–" : `${m.median_minutes_to_resolve} min`} />
          <Stat label="Needs attention" value={m.needs_attention} warn={m.needs_attention > 0} />
          <Stat label="₹ per rescue (LLM)" value={m.cost_per_rescue_inr == null ? "–" : `₹${m.cost_per_rescue_inr}`} />
        </section>
      )}

      <section className="toolbar">
        <input
          placeholder="Search AWB or conversation id"
          defaultValue={query.q}
          onKeyDown={(e) => e.key === "Enter" && setFilter("q", (e.target as HTMLInputElement).value.trim())}
          aria-label="Search"
        />
        <Select label="State" value={query.state} options={filters?.states} onChange={(v) => setFilter("state", v)} />
        <Select label="Reason" value={query.reason} options={filters?.reasons} onChange={(v) => setFilter("reason", v)} />
        <Select label="Brand" value={query.brand} options={filters?.brands} onChange={(v) => setFilter("brand", v)} />
        <Select label="Language" value={query.language} options={filters?.languages} onChange={(v) => setFilter("language", v)} />
        <Select label="Mode" value={query.mode} options={["agent", "human"]} onChange={(v) => setFilter("mode", v)} />
        <label className="check">
          <input type="checkbox" checked={query.attention === "true"} onChange={(e) => setFilter("attention", e.target.checked ? "true" : "")} />
          Needs attention
        </label>
        <span className="spacer" />
        {simulateEnabled && <SimulateButton />}
      </section>

      {list.error && <p className="error">{list.error}</p>}
      <table className="list">
        <thead>
          <tr>
            <th></th><th>AWB</th><th>Brand</th><th>Reason</th><th>State</th><th>Lang</th><th>Last message</th><th>Activity</th><th></th>
          </tr>
        </thead>
        <tbody>
          {list.data?.items.map((r) => (
            <tr key={r.id} className={r.needs_attention ? "attention" : ""}>
              <td title={r.attention_reason ?? ""}>{r.needs_attention ? "⚠" : r.mode === "human" ? "👤" : ""}</td>
              <td><Link to={`/ops/c/${r.id}`}>{r.awb}</Link></td>
              <td>{r.brand}</td>
              <td className="small">{r.reason_code}</td>
              <td><span className={`badge s-${r.state}`}>{r.state}</span>{r.outcome && <span className="muted small"> {r.outcome}</span>}</td>
              <td>{r.language}</td>
              <td className="preview">{r.last_message}</td>
              <td className="small muted">{timeAgo(r.last_activity_at)}</td>
              <td className="small"><a href={`/chat/${r.id}`} target="_blank" rel="noreferrer" title="Open the customer's side of this chat">Chat ↗</a></td>
            </tr>
          ))}
          {list.data && list.data.items.length === 0 && (
            <tr><td colSpan={9} className="muted center">No conversations match these filters.</td></tr>
          )}
        </tbody>
      </table>
      {list.data && totalPages > 1 && (
        <div className="pager">
          <button disabled={page <= 1} onClick={() => setFilter("page", String(page - 1))}>← Prev</button>
          <span className="muted small">Page {page} of {totalPages} ({list.data.total})</span>
          <button disabled={page >= totalPages} onClick={() => setFilter("page", String(page + 1))}>Next →</button>
        </div>
      )}
    </div>
  );
}

function Stat({ label, value, hint, warn }: { label: string; value: string | number; hint?: string; warn?: boolean }) {
  return (
    <div className={`stat ${warn ? "warn" : ""}`}>
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
      {hint && <div className="muted small">{hint}</div>}
    </div>
  );
}

function Select({ label, value, options, onChange }: { label: string; value: string; options?: string[]; onChange: (v: string) => void }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} aria-label={label}>
      <option value="">{label}: all</option>
      {options?.map((o) => <option key={o} value={o}>{o}</option>)}
    </select>
  );
}

function SimulateButton() {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("CUSTOMER_NOT_REACHABLE");
  const [language, setLanguage] = useState("en");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  async function go() {
    setBusy(true);
    setError(null);
    try {
      const r = await api<{ conversation_id: string }>("/api/ops/simulate", { body: { reason_code: reason, language } });
      navigate(`/ops/c/${r.conversation_id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  if (!open) return <button onClick={() => setOpen(true)}>+ Simulate NDR</button>;
  return (
    <span className="simulate">
      <select value={reason} onChange={(e) => setReason(e.target.value)} aria-label="Reason">
        {["CUSTOMER_NOT_REACHABLE", "ADDRESS_ISSUE", "FUTURE_DELIVERY_REQUESTED", "CUSTOMER_REFUSED", "COD_NOT_READY"].map((r) => (
          <option key={r}>{r}</option>
        ))}
      </select>
      <select value={language} onChange={(e) => setLanguage(e.target.value)} aria-label="Preferred language">
        <option value="en">en</option><option value="hi">hi</option><option value="ta">ta</option>
      </select>
      <button onClick={go} disabled={busy}>{busy ? "Creating…" : "Create"}</button>
      <button className="link" onClick={() => setOpen(false)}>Cancel</button>
      {error && <span className="error small">{error}</span>}
    </span>
  );
}
