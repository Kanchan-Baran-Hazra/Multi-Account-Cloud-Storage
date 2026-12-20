import { useCallback, useEffect, useState } from "react";
import NavBar from "./components/NavBar.jsx";
import useAuth from "./hooks/useAuth.js";
import AccountsPage from "./pages/AccountsPage.jsx";
import DashboardPage from "./pages/DashboardPage.jsx";
import FilesPage from "./pages/FilesPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";

export default function App() {
  const auth = useAuth();
  const [page, setPage] = useState("dashboard");
  const [notice, setNotice] = useState(null);
  const notify = useCallback((text, isError = false) => setNotice({ text, isError, id: Date.now() }), []);

  // Google redirects back here as /?connected=1 or /?account_error=...
  useEffect(() => {
    const p = new URLSearchParams(window.location.search);
    if (p.has("connected")) { setPage("accounts"); notify("Google account connected."); }
    if (p.has("account_error")) { setPage("accounts"); notify(`Could not connect the account: ${p.get("account_error")}`, true); }
    if (p.size) window.history.replaceState({}, "", window.location.pathname);
  }, [notify]);

  useEffect(() => {
    if (!notice) return;
    const t = setTimeout(() => setNotice(null), notice.isError ? 9000 : 4000);
    return () => clearTimeout(t);
  }, [notice]);

  if (auth.loading) return <p className="muted pad">Loading…</p>;
  if (!auth.user) return <LoginPage onLogin={auth.login} onRegister={auth.register} />;

  return (
    <div className="shell">
      <NavBar page={page} onNavigate={setPage} user={auth.user} onLogout={auth.logout} />
      <main className="main">
        {notice && <div className={notice.isError ? "toast bad" : "toast"} role="status" onClick={() => setNotice(null)}>{notice.text}</div>}
        {page === "dashboard" && <DashboardPage onNavigate={setPage} />}
        {page === "files" && <FilesPage notify={notify} />}
        {page === "accounts" && <AccountsPage notify={notify} />}
      </main>
    </div>
  );
}
