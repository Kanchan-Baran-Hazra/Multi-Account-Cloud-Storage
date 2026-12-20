import { fmtBytes } from "../services/format.js";
import { accountColor } from "./PoolBar.jsx";

export default function AccountCard({ account, index, onRefresh, onRemove, busy }) {
  const a = account;
  const pct = a.quota_total ? Math.min(100, (100 * a.quota_used) / a.quota_total) : 0;
  return (
    <article className="card account">
      <header>
        <span className="dot" style={{ background: accountColor(index) }} />
        <div className="grow">
          <h3>{a.display_name}</h3>
          <div className="muted small">{a.provider === "google_drive" ? "Google Drive" : "Local folder (test)"}{a.display_name !== a.email ? ` · ${a.email}` : ""}</div>
        </div>
        <span className={`badge ${a.status === "active" ? "ok" : "bad"}`}>{a.status === "active" ? "Working" : "Needs attention"}</span>
      </header>
      <div className="meter"><div style={{ width: `${pct}%`, background: accountColor(index) }} /></div>
      <div className="muted small">
        {a.quota_total == null ? `${fmtBytes(a.quota_used)} used, no storage limit` : `${fmtBytes(a.quota_used)} used of ${fmtBytes(a.quota_total)} (${fmtBytes(a.free)} free)`}
      </div>
      <div className="muted small">{a.app_chunks} pieces of your files here ({fmtBytes(a.app_bytes)})</div>
      {a.last_error && a.status !== "active" && <p className="error small">{a.last_error}</p>}
      <footer>
        <button className="btn" disabled={busy} onClick={() => onRefresh(a)}>{a.status === "active" ? "Refresh" : "Reconnect check"}</button>
        <button className="btn danger" disabled={busy} onClick={() => onRemove(a)}>Disconnect</button>
      </footer>
    </article>
  );
}
