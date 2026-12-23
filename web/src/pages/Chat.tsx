import { FormEvent, useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { api, clock } from "../api";

interface Msg {
  id: number;
  role: string;
  text: string;
  at: string;
}

// WhatsApp-style customer page. Stands in for the real WhatsApp channel (out of scope).
export default function Chat() {
  const { id } = useParams();
  const [brand, setBrand] = useState("");
  const [messages, setMessages] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const lastId = useRef(0);
  const bottom = useRef<HTMLDivElement>(null);

  async function poll() {
    try {
      const r = await api<{ brand: string; messages: Msg[] }>(`/api/chat/${id}?after=${lastId.current}`);
      setBrand(r.brand);
      if (r.messages.length) {
        lastId.current = r.messages[r.messages.length - 1].id;
        setMessages((prev) => [...prev, ...r.messages.filter((m) => !prev.some((p) => p.id === m.id))]);
      }
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  useEffect(() => {
    lastId.current = 0;
    setMessages([]);
    poll();
    const t = setInterval(poll, 2000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  // Braces matter: newer Chrome returns a Promise from scrollIntoView, and React would call it as the cleanup.
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length]);

  async function send(e: FormEvent) {
    e.preventDefault();
    const t = text.trim();
    if (!t) return;
    setSending(true);
    setText("");
    try {
      await api(`/api/chat/${id}/messages`, { body: { text: t } });
      await poll();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setText(t);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="phone">
      <header className="phone-head">
        <div className="avatar">{brand.slice(0, 1) || "D"}</div>
        <div>
          <strong>{brand || "Delivery update"}</strong>
          <div className="small">via Dellivery</div>
        </div>
      </header>
      <div className="phone-body">
        {messages.map((m) => (
          <div key={m.id} className={`wa ${m.role === "customer" ? "out" : "in"}`}>
            <div className="wa-text">{m.text}</div>
            <div className="wa-time">{clock(m.at)}</div>
          </div>
        ))}
        {sending && <div className="wa in typing">…</div>}
        <div ref={bottom} />
      </div>
      {error && <div className="error small center">{error}</div>}
      <form className="phone-input" onSubmit={send}>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Type a message" aria-label="Message" disabled={sending} />
        <button type="submit" disabled={sending || !text.trim()} aria-label="Send">➤</button>
      </form>
    </div>
  );
}
