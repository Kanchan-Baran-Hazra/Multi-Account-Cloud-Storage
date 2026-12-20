import { fmtBytes } from "../services/format.js";

const COLORS = ["#00677F", "#9A6200", "#6B4FA0", "#2F7D4F", "#B03A2E", "#3C5A99"];
export const accountColor = (i) => COLORS[i % COLORS.length];

// One bar for the whole pool: each connected account is a segment sized by its capacity,
// filled to the amount already used.
export default function PoolBar({ accounts }) {
  const sized = accounts.filter((a) => a.quota_total != null);
  if (sized.length === 0) return null;
  return (
    <div>
      <div className="pool" role="img" aria-label="Storage used in each connected account">
        {sized.map((a) => {
          const i = accounts.indexOf(a);
          const pct = Math.min(100, (100 * a.quota_used) / a.quota_total);
          return (
            <div key={a.id} className={`pool-seg${a.status !== "active" ? " is-off" : ""}`} style={{ flexGrow: a.quota_total }}
                 title={`${a.display_name}: ${fmtBytes(a.quota_used)} of ${fmtBytes(a.quota_total)}`}>
              <div className="pool-fill" style={{ width: `${pct}%`, background: accountColor(i) }} />
            </div>
          );
        })}
      </div>
      <ul className="legend">
        {sized.map((a) => (
          <li key={a.id}>
            <span className="dot" style={{ background: accountColor(accounts.indexOf(a)) }} />
            <span className="legend-name">{a.display_name}</span>
            <span className="muted">{fmtBytes(a.quota_used)} of {fmtBytes(a.quota_total)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
