import { Link } from "react-router-dom";

export default function Home() {
  return (
    <div className="center-page">
      <div className="card narrow">
        <h1>Dellivery NDR Rescue</h1>
        <p className="muted">
          When a cash-on-delivery parcel fails, an agent chats with the customer in their language, fixes the problem
          (new slot, corrected address, pay online, or return) and writes the result back to the TMS.
        </p>
        <ul className="plain">
          <li><Link to="/ops">Ops console</Link>: live conversations, takeover, and a Metrics tab (login needed)</li>
          <li>Customer chat: the "Chat ↗" link on any row of the console, or "+ Simulate NDR" to start a new one</li>
          <li><a href="/docs">API docs</a> (OpenAPI)</li>
        </ul>
      </div>
    </div>
  );
}
