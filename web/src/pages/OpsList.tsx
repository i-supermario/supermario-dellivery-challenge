import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, label, qs, timeAgo, usePoll } from "../api";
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
  const [devTools, setDevTools] = useState(false);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const page = Number(params.get("page") || 1);
  const query = Object.fromEntries(FILTER_KEYS.map((k) => [k, params.get(k) ?? ""]));

  useEffect(() => {
    api<Filters>("/api/ops/filters").then(setFilters).catch(() => {});
    api<{ simulate_enabled: boolean; dev_tools: boolean }>("/api/config")
      .then((c) => { setSimulateEnabled(c.simulate_enabled); setDevTools(c.dev_tools); })
      .catch(() => {});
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
    if (key !== "page") next.delete("page");
    setParams(next);
  }

  const navigate = useNavigate();
  const m = metrics.data;
  const filtered = FILTER_KEYS.some((k) => query[k]);
  const pageIds = list.data?.items.map((r) => r.id) ?? [];
  const allOnPage = pageIds.length > 0 && pageIds.every((id) => selected.has(id));

  function toggle(ids: string[], on: boolean) {
    const next = new Set(selected);
    ids.forEach((id) => (on ? next.add(id) : next.delete(id)));
    setSelected(next);
  }
  // The server answers with Content-Disposition: attachment, so the browser downloads instead of navigating.
  const download = (ids?: string[]) => window.location.assign("/api/ops/transcripts" + qs({ ids: ids?.join(",") ?? "" }));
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

      <section className="toolbar card">
        <input
          type="search"
          placeholder="Search AWB or conversation id, press Enter"
          defaultValue={query.q}
          key={query.q}
          onKeyDown={(e) => e.key === "Enter" && setFilter("q", (e.target as HTMLInputElement).value.trim())}
          aria-label="Search"
        />
        <Select name="State" value={query.state} options={filters?.states} onChange={(v) => setFilter("state", v)} />
        <Select name="Reason" value={query.reason} options={filters?.reasons} onChange={(v) => setFilter("reason", v)} />
        <Select name="Brand" raw value={query.brand} options={filters?.brands} onChange={(v) => setFilter("brand", v)} />
        <Select name="Language" value={query.language} options={filters?.languages} onChange={(v) => setFilter("language", v)} />
        <Select name="Handled by" value={query.mode} options={["agent", "human"]} onChange={(v) => setFilter("mode", v)} />
        <label className="check">
          <input type="checkbox" checked={query.attention === "true"} onChange={(e) => setFilter("attention", e.target.checked ? "true" : "")} />
          Needs attention only
        </label>
        {filtered && <button className="link" onClick={() => setParams(new URLSearchParams())}>Clear filters</button>}
        <span className="spacer" />
        {simulateEnabled && <SimulateButton />}
      </section>

      <div className="list-head">
        <h2>Conversations</h2>
        {list.data && <span className="muted small">{list.data.total} {filtered ? "matching" : "total"}</span>}
        {devTools && (
          <span className="dev-tools">
            <span className="badge">Dev</span>
            {selected.size > 0 && (
              <>
                <button className="secondary" onClick={() => download([...selected])}>Download selected ({selected.size})</button>
                <button className="link" onClick={() => setSelected(new Set())}>Clear selection</button>
              </>
            )}
            <button className="secondary" onClick={() => download()}>Download all transcripts</button>
          </span>
        )}
      </div>
      {list.error && <p className="error">{list.error}</p>}
      <table className="list">
        <thead>
          <tr>
            {devTools && (
              <th className="select">
                <input type="checkbox" checked={allOnPage} onChange={(e) => toggle(pageIds, e.target.checked)} aria-label="Select all on this page" />
              </th>
            )}
            <th>AWB</th><th>Status</th><th>Reason</th><th>Brand</th><th>Language</th><th>Last message</th><th className="right">Activity</th>
          </tr>
        </thead>
        <tbody>
          {list.data?.items.map((r) => (
            <tr
              key={r.id}
              className={`row-link ${r.needs_attention ? "attention" : ""}`}
              onClick={() => navigate(`/ops/c/${r.id}`)}
            >
              {/* the AWB is a real link so keyboard and middle-click still work; the row click is a convenience */}
              {devTools && (
                <td className="select" onClick={(e) => e.stopPropagation()}>
                  <input type="checkbox" checked={selected.has(r.id)} onChange={(e) => toggle([r.id], e.target.checked)} aria-label={`Select ${r.awb}`} />
                </td>
              )}
              <td><Link to={`/ops/c/${r.id}`} className="awb" onClick={(e) => e.stopPropagation()}>{r.awb}</Link></td>
              <td className="status">
                <span className={`badge s-${r.state}`}>{label(r.state)}</span>
                {r.outcome && <span className="badge outline">{label(r.outcome)}</span>}
                {r.mode === "human" && <span className="badge human">Human</span>}
                {r.needs_attention && <span className="badge attn" title={r.attention_reason ?? ""}>Needs attention</span>}
              </td>
              <td>{label(r.reason_code)}</td>
              <td>{r.brand}</td>
              <td>{label(r.language)}</td>
              <td className="preview" title={r.last_message}>{r.last_message || <span className="muted">–</span>}</td>
              <td className="small muted right nowrap">{timeAgo(r.last_activity_at)}</td>
            </tr>
          ))}
          {list.data && list.data.items.length === 0 && (
            <tr><td colSpan={devTools ? 8 : 7} className="muted center empty">No conversations match these filters.</td></tr>
          )}
          {!list.data && !list.error && (
            <tr><td colSpan={devTools ? 8 : 7} className="muted center empty">Loading…</td></tr>
          )}
        </tbody>
      </table>
      {list.data && totalPages > 1 && (
        <div className="pager">
          <button className="secondary" disabled={page <= 1} onClick={() => setFilter("page", String(page - 1))}>← Prev</button>
          <span className="muted small">Page {page} of {totalPages}</span>
          <button className="secondary" disabled={page >= totalPages} onClick={() => setFilter("page", String(page + 1))}>Next →</button>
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

function Select({ name, value, options, raw, onChange }: { name: string; value: string; options?: string[]; raw?: boolean; onChange: (v: string) => void }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} aria-label={name} className={value ? "active" : ""}>
      <option value="">{name}: all</option>
      {options?.map((o) => <option key={o} value={o}>{raw ? o : label(o)}</option>)}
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

  if (!open) return <button className="secondary" onClick={() => setOpen(true)}>+ Simulate NDR</button>;
  return (
    <span className="simulate">
      <select value={reason} onChange={(e) => setReason(e.target.value)} aria-label="Reason">
        {["CUSTOMER_NOT_REACHABLE", "ADDRESS_ISSUE", "FUTURE_DELIVERY_REQUESTED", "CUSTOMER_REFUSED", "COD_NOT_READY"].map((r) => (
          <option key={r} value={r}>{label(r)}</option>
        ))}
      </select>
      <select value={language} onChange={(e) => setLanguage(e.target.value)} aria-label="Preferred language">
        {["en", "hi", "ta"].map((l) => <option key={l} value={l}>{label(l)}</option>)}
      </select>
      <button onClick={go} disabled={busy}>{busy ? "Creating…" : "Create"}</button>
      <button className="link" onClick={() => setOpen(false)}>Cancel</button>
      {error && <span className="error small">{error}</span>}
    </span>
  );
}
