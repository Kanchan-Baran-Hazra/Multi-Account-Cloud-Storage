import { useEffect, useState } from "react";
import PoolBar from "../components/PoolBar.jsx";
import { api } from "../services/api.js";
import { fmtBytes } from "../services/format.js";

export default function DashboardPage({ onNavigate }) {
  const [s, setS] = useState(null);
  const [error, setError] = useState("");
  const load = (refresh) => api.summary(refresh).then(setS).catch((e) => setError(e.message));
  useEffect(() => { load(true); }, []);

  if (error) return <p className="error">{error}</p>;
  if (!s) return <p className="muted">Loading…</p>;

  if (s.accounts.length === 0) {
    return (
      <div className="empty big">
        <h2>Connect your first account</h2>
        <p>Once an account is connected, its free space joins the pool and you can start uploading.</p>
        <button className="btn primary" onClick={() => onNavigate("accounts")}>Connect an account</button>
      </div>
    );
  }
  const saved = Math.max(0, s.logical_bytes - s.stored_bytes);
  return (
    <>
      <h1>Your pool</h1>
      <section className="card">
        <div className="pool-head">
          <div><div className="big-num">{fmtBytes(s.free)}</div><div className="muted">free of {fmtBytes(s.capacity)} across {s.accounts.length} account{s.accounts.length === 1 ? "" : "s"}</div></div>
          <button className="btn" onClick={() => load(true)}>Refresh</button>
        </div>
        <PoolBar accounts={s.accounts} />
        {s.has_unlimited && <p className="muted small">An account without a storage limit is not counted in the totals.</p>}
      </section>
      <section className="stats">
        <div className="card"><div className="muted small">Files stored</div><div className="stat">{s.files}</div></div>
        <div className="card"><div className="muted small">Size of your files</div><div className="stat">{fmtBytes(s.logical_bytes)}</div></div>
        <div className="card"><div className="muted small">Space they take</div><div className="stat">{fmtBytes(s.stored_bytes)}</div></div>
        <div className="card"><div className="muted small">Saved by compression</div><div className="stat">{fmtBytes(saved)}</div></div>
      </section>
    </>
  );
}
