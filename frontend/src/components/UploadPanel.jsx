export default function UploadPanel({ items, onDismiss }) {
  if (items.length === 0) return null;
  return (
    <section className="card uploads" aria-live="polite">
      <h3>Uploads</h3>
      <ul>
        {items.map((u) => (
          <li key={u.key}>
            <div className="row">
              <span className="grow ellipsis">{u.name}</span>
              <span className={u.error ? "error small" : "muted small"}>
                {u.error || (u.note ? u.note : u.percent < 100 ? `Sending ${u.percent}%` : "Sent")}
              </span>
              {(u.error || u.percent === 100) && <button className="link" onClick={() => onDismiss(u.key)}>Dismiss</button>}
            </div>
            {!u.error && u.percent < 100 && <div className="meter thin"><div style={{ width: `${u.percent}%` }} /></div>}
          </li>
        ))}
      </ul>
    </section>
  );
}
