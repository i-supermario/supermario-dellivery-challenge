import { useState } from "react";
import { api, clock, label, usePoll } from "../api";

// Brand settings: defaults come from the code; a brand row stores only what it overrides (null = default).

interface Config {
  tone: string;
  allowed_actions: string[];
  languages: string[];
}

interface Brand {
  brand: string;
  tone: string | null;
  allowed_actions: string[] | null;
  languages: string[] | null;
  effective: Config;
  updated_by: string;
  updated_at: string | null;
}

interface BrandsData {
  defaults: Config;
  options: { tones: string[]; actions: string[]; languages: string[] };
  brands: Brand[];
  unconfigured: string[];
}

const ACTION_NAMES: Record<string, string> = {
  reattempt: "Re-attempt delivery",
  address: "Change address",
  prepaid: "Pay online (prepaid)",
  rto: "Return to brand (RTO)",
};
const actionName = (a: string) => ACTION_NAMES[a] ?? a;

export default function OpsBrands() {
  const { data, error, refresh } = usePoll(() => api<BrandsData>("/api/ops/brands"), 30000, []);
  const [editing, setEditing] = useState<string | null>(null);
  const [newBrand, setNewBrand] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);

  async function reset(brand: string) {
    if (!confirm(`Reset ${brand} to the default settings?`)) return;
    try {
      await api(`/api/ops/brands/${encodeURIComponent(brand)}`, { method: "DELETE" });
      setActionError(null);
      refresh();
    } catch (e) {
      setActionError(e instanceof Error ? e.message : String(e));
    }
  }

  function add() {
    const name = newBrand.trim();
    if (!name) return;
    setEditing(name);
    setNewBrand("");
  }

  if (!data) return error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>;
  const isNew = editing !== null && !data.brands.some((b) => b.brand === editing);

  return (
    <div>
      <section className="toolbar card">
        <h2>Brands</h2>
        <span className="spacer" />
        <input
          list="unconfigured-brands"
          value={newBrand}
          onChange={(e) => setNewBrand(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && add()}
          placeholder="Brand name"
          aria-label="Brand name"
          maxLength={100}
        />
        <datalist id="unconfigured-brands">
          {data.unconfigured.map((b) => <option key={b} value={b} />)}
        </datalist>
        <button className="secondary" onClick={add} disabled={!newBrand.trim()}>+ Configure brand</button>
      </section>
      <p className="muted small">
        Brands not listed here use the defaults: {label(data.defaults.tone)} greeting, all actions
        ({data.defaults.allowed_actions.map(actionName).join(", ")}), and replies in{" "}
        {data.defaults.languages.map(label).join(", ")}. Other languages fall back to English. Changes apply from the
        customer's next message.
      </p>
      {(error || actionError) && <p className="error">{actionError ?? error}</p>}
      <table className="list">
        <thead>
          <tr>
            <th>Brand</th>
            <th>Greeting tone</th>
            <th>Allowed actions</th>
            <th>Reply languages</th>
            <th>Last changed</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {isNew && (
            <Editor key={editing} brand={editing} data={data} onDone={() => { setEditing(null); refresh(); }} />
          )}
          {data.brands.map((b) =>
            editing === b.brand ? (
              <Editor key={b.brand} brand={b.brand} current={b} data={data} onDone={() => { setEditing(null); refresh(); }} />
            ) : (
              <tr key={b.brand}>
                <td><strong>{b.brand}</strong></td>
                <td><Value overridden={b.tone !== null}>{label(b.effective.tone)}</Value></td>
                <td><Value overridden={b.allowed_actions !== null}>{b.effective.allowed_actions.map(actionName).join(", ")}</Value></td>
                <td><Value overridden={b.languages !== null}>{b.effective.languages.map(label).join(", ")}</Value></td>
                <td className="muted small nowrap">{clock(b.updated_at)} · {b.updated_by}</td>
                <td className="right nowrap">
                  <button className="link" onClick={() => setEditing(b.brand)}>Edit</button>
                  <button className="link" onClick={() => reset(b.brand)}>Reset</button>
                </td>
              </tr>
            ),
          )}
          {!data.brands.length && !isNew && (
            <tr><td colSpan={6} className="empty center muted">No brand has its own settings yet.</td></tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

function Value({ overridden, children }: { overridden: boolean; children: React.ReactNode }) {
  return overridden ? <span>{children}</span> : <span className="muted">{children} <span className="small">(default)</span></span>;
}

function Editor({ brand, current, data, onDone }: { brand: string; current?: Brand; data: BrandsData; onDone: () => void }) {
  const eff = current?.effective ?? data.defaults;
  const [tone, setTone] = useState(current?.tone ?? "");
  const [actions, setActions] = useState(new Set(eff.allowed_actions));
  const [langs, setLangs] = useState(new Set(eff.languages));
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  // Every option ticked is the default, so it is stored as null and follows any later change to the defaults.
  const asOverride = (picked: Set<string>, all: string[]) =>
    all.every((x) => picked.has(x)) ? null : all.filter((x) => picked.has(x));

  async function save() {
    if (!actions.size || !langs.size) {
      setErr("Pick at least one action and one language.");
      return;
    }
    setBusy(true);
    try {
      await api(`/api/ops/brands/${encodeURIComponent(brand)}`, {
        method: "PUT",
        body: {
          tone: tone || null,
          allowed_actions: asOverride(actions, data.options.actions),
          languages: asOverride(langs, data.options.languages),
        },
      });
      onDone();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  }

  return (
    <tr>
      <td><strong>{brand}</strong></td>
      <td>
        <select value={tone} onChange={(e) => setTone(e.target.value)} aria-label={`Greeting tone for ${brand}`}>
          <option value="">Default ({label(data.defaults.tone)})</option>
          {data.options.tones.map((t) => <option key={t} value={t}>{label(t)}</option>)}
        </select>
      </td>
      <td><Checks options={data.options.actions} picked={actions} onChange={setActions} name={actionName} /></td>
      <td><Checks options={data.options.languages} picked={langs} onChange={setLangs} name={label} /></td>
      <td>{err && <span className="error small">{err}</span>}</td>
      <td className="right nowrap">
        <button onClick={save} disabled={busy}>{busy ? "Saving…" : "Save"}</button>
        <button className="link" onClick={onDone} disabled={busy}>Cancel</button>
      </td>
    </tr>
  );
}

function Checks({ options, picked, onChange, name }: {
  options: string[]; picked: Set<string>; onChange: (s: Set<string>) => void; name: (v: string) => string;
}) {
  function toggle(v: string) {
    const next = new Set(picked);
    if (next.has(v)) next.delete(v);
    else next.add(v);
    onChange(next);
  }
  return (
    <div>
      {options.map((o) => (
        <label key={o} className="check">
          <input type="checkbox" checked={picked.has(o)} onChange={() => toggle(o)} /> {name(o)}
        </label>
      ))}
    </div>
  );
}
