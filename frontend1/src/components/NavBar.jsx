const ITEMS = [["dashboard", "Overview"], ["files", "Files"], ["accounts", "Accounts"]];

export default function NavBar({ page, onNavigate, user, onLogout }) {
  return (
    <nav className="rail" aria-label="Main">
      <div className="brand">Pooled Drive</div>
      <ul>
        {ITEMS.map(([id, label]) => (
          <li key={id}>
            <button className={page === id ? "nav-btn active" : "nav-btn"} aria-current={page === id ? "page" : undefined}
                    onClick={() => onNavigate(id)}>{label}</button>
          </li>
        ))}
      </ul>
      <div className="rail-foot">
        <div className="muted small" title={user.email}>{user.email}</div>
        <button className="link" onClick={onLogout}>Sign out</button>
      </div>
    </nav>
  );
}
