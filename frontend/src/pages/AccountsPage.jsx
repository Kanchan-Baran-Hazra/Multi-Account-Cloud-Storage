import { useEffect, useState } from "react";
import AccountCard from "../components/AccountCard.jsx";
import { api } from "../services/api.js";

export default function AccountsPage({ notify }) {
  const [accounts, setAccounts] = useState(null);
  const [busy, setBusy] = useState(false);
  const [local, setLocal] = useState({ name: "", quota: 500 });
  const load = () => api.accounts().then(setAccounts).catch((e) => notify(e.message, true));
  useEffect(() => { load(); }, []);

  const run = async (fn, okMsg) => {
    setBusy(true);
    try { await fn(); if (okMsg) notify(okMsg); await load(); }
    catch (e) { notify(e.message, true); }
    finally { setBusy(false); }
  };

  const connectGoogle = () => run(async () => { window.location.href = (await api.connectGoogle()).auth_url; });
  const addLocal = (e) => { e.preventDefault(); run(() => api.addLocalAccount(local.name, Number(local.quota)).then(() => setLocal({ name: "", quota: 500 })), "Test account added."); };
  const refresh = (a) => run(() => api.refreshAccount(a.id), "Account checked.");
  const remove = (a) => {
    if (!window.confirm(`Disconnect ${a.display_name}?`)) return;
    run(async () => {
      try { await api.removeAccount(a.id); }
      catch (e) {
        if (!/force=true/.test(e.message)) throw e;
        if (window.confirm(`${e.message}\n\nDisconnect anyway?`)) await api.removeAccount(a.id, true);
      }
    }, "Account disconnected.");
  };

  return (
    <>
      <div className="page-head">
        <h1>Accounts</h1>
        <button className="btn primary" disabled={busy} onClick={connectGoogle}>Connect a Google account</button>
      </div>
      {accounts === null ? <p className="muted">Loading…</p> : accounts.length === 0 ? (
        <div className="empty">No accounts yet. Connect a Google account to add its free space to your pool.</div>
      ) : (
        <div className="grid">{accounts.map((a, i) => <AccountCard key={a.id} account={a} index={i} busy={busy} onRefresh={refresh} onRemove={remove} />)}</div>
      )}
      <details className="card dev">
        <summary>Try it without Google</summary>
        <p className="muted small">Adds a folder on the server that behaves like a Drive account. Useful for testing the pool before you set up Google sign-in.</p>
        <form className="inline-form" onSubmit={addLocal}>
          <label>Name<input required maxLength={40} value={local.name} onChange={(e) => setLocal({ ...local, name: e.target.value })} /></label>
          <label>Size (MB)<input type="number" min={1} required value={local.quota} onChange={(e) => setLocal({ ...local, quota: e.target.value })} /></label>
          <button className="btn" disabled={busy}>Add test account</button>
        </form>
      </details>
    </>
  );
}
