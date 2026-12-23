import { FormEvent, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, clock, label, usePoll } from "../api";

interface Detail {
  conversation: {
    id: string;
    state: string;
    mode: string;
    language: string;
    outcome: Record<string, unknown> | null;
    needs_attention: boolean;
    attention_reason: string | null;
    llm_cost_inr: number;
    created_at: string;
    resolved_at: string | null;
    reminder_sent_at: string | null;
  };
  shipment: {
    awb: string;
    ndr_id: string;
    brand: string;
    reason_code: string;
    courier_remark: string | null;
    attempt_no: number | null;
    cod_amount: number | null;
    customer_name: string | null;
    customer_phone: string | null;
    city: string | null;
    address: unknown;
    preferred_language: string | null;
    opted_out: boolean;
  };
  messages: { id: number; role: string; text: string; at: string }[];
  timeline: { id: number; type: string; detail: Record<string, unknown> | null; at: string }[];
  tms_writes: {
    id: number;
    action: string;
    payload: Record<string, unknown>;
    status: string;
    attempts: number;
    last_error: string | null;
    key: string;
    created_at: string;
    done_at: string | null;
  }[];
}

export default function OpsConversation() {
  const { id } = useParams();
  const { data, error, refresh } = usePoll(() => api<Detail>(`/api/ops/conversations/${id}`), 3000, [id]);
  const [text, setText] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function act(path: string, body?: unknown) {
    setBusy(true);
    setActionError(null);
    try {
      await api(`/api/ops/conversations/${id}/${path}`, { method: "POST", body });
      await refresh();
      return true;
    } catch (e) {
      setActionError(e instanceof Error ? e.message : String(e));
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function send(e: FormEvent) {
    e.preventDefault();
    if (text.trim() && (await act("messages", { text: text.trim() }))) setText("");
  }

  if (error && !data) return <p className="error">{error}</p>;
  if (!data) return <p className="muted">Loading…</p>;
  const { conversation: c, shipment: s } = data;
  const human = c.mode === "human";

  return (
    <div className="detail">
      <div className="detail-head">
        <Link to="/ops">← All conversations</Link>
        <h2>
          {s.awb} <span className={`badge s-${c.state}`}>{label(c.state)}</span>{" "}
          <span className={`badge ${human ? "human" : ""}`}>{human ? "Human" : "Agent"}</span>
        </h2>
        <span className="spacer" />
        <a href={`/chat/${c.id}`} target="_blank" rel="noreferrer">Open customer chat ↗</a>
      </div>

      {c.needs_attention && (
        <div className="banner warn">
          ⚠ Needs attention: {c.attention_reason ?? "unknown"}
          <button onClick={() => act("resolve-attention")} disabled={busy}>Mark handled</button>
        </div>
      )}
      {actionError && <p className="error">{actionError}</p>}

      <div className="columns">
        <section className="transcript card">
          <h3>Conversation</h3>
          <div className="messages">
            {data.messages.map((m) => (
              <div key={m.id} className={`msg ${m.role}`}>
                <div className="bubble">{m.text}</div>
                <div className="meta">{m.role} · {clock(m.at)}</div>
              </div>
            ))}
            {data.messages.length === 0 && <p className="muted">No messages.</p>}
          </div>
          <div className="takeover">
            {human ? (
              <>
                <form onSubmit={send} className="composer">
                  <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Reply as ops…" disabled={s.opted_out} aria-label="Reply" />
                  <button type="submit" disabled={busy || !text.trim() || s.opted_out}>Send</button>
                </form>
                <button onClick={() => act("handback")} disabled={busy}>Hand back to agent</button>
              </>
            ) : (
              <button onClick={() => act("takeover")} disabled={busy}>Take over</button>
            )}
            {s.opted_out && <span className="muted small">Customer opted out. Messaging is blocked.</span>}
          </div>
        </section>

        <aside>
          <section className="card">
            <h3>Shipment</h3>
            <dl>
              <dt>Brand</dt><dd>{s.brand}</dd>
              <dt>Reason</dt><dd>{label(s.reason_code)}</dd>
              <dt>Courier remark</dt><dd>{s.courier_remark ?? "–"}</dd>
              <dt>Attempt</dt><dd>{s.attempt_no ?? "–"}</dd>
              <dt>COD</dt><dd>{s.cod_amount != null ? `₹${s.cod_amount}` : "–"}</dd>
              <dt>Customer</dt><dd>{s.customer_name ?? "–"}</dd>
              <dt>Phone</dt><dd>{s.customer_phone ?? "–"}</dd>
              <dt>City</dt><dd>{s.city ?? "–"}</dd>
              <dt>Language</dt><dd>{c.language} (preferred {s.preferred_language ?? "–"})</dd>
              <dt>Outcome</dt><dd>{c.outcome ? <code>{JSON.stringify(c.outcome)}</code> : "–"}</dd>
              <dt>LLM cost</dt><dd>₹{c.llm_cost_inr}</dd>
              <dt>NDR id</dt><dd className="small">{s.ndr_id}</dd>
            </dl>
          </section>

          <section className="card">
            <h3>TMS writes</h3>
            {data.tms_writes.length === 0 && <p className="muted small">None yet.</p>}
            {data.tms_writes.map((w) => (
              <div key={w.id} className="write">
                <span className={`badge w-${w.status}`}>{w.status}</span> <strong>{w.action}</strong>{" "}
                <code className="small">{JSON.stringify(w.payload)}</code>
                <div className="muted small">
                  key {w.key}… · {w.attempts} attempt{w.attempts === 1 ? "" : "s"}
                  {w.done_at && ` · done ${clock(w.done_at)}`}
                  {w.last_error && ` · ${w.last_error}`}
                </div>
              </div>
            ))}
          </section>

          <section className="card">
            <h3>Timeline</h3>
            <ol className="timeline">
              {data.timeline.map((e) => (
                <li key={e.id}>
                  <span className="muted small">{clock(e.at)}</span> <strong>{e.type}</strong>
                  {e.detail && Object.keys(e.detail).length > 0 && <div className="small muted">{summarize(e.detail)}</div>}
                </li>
              ))}
            </ol>
          </section>
        </aside>
      </div>
    </div>
  );
}

function summarize(detail: Record<string, unknown>): string {
  return Object.entries(detail)
    .map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : String(v)}`)
    .join(" · ")
    .slice(0, 300);
}
