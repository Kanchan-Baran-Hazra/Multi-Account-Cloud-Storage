import { mediaUrl } from "../services/api.js";
import { fmtBytes, fmtDate, previewKind } from "../services/format.js";

const COLS = [["name", "Name"], ["size", "Size"], ["created_at", "Added"]];

export default function FileTable({ files, folders, sort, order, onSort, onOpenFolder, onPreview, onRename, onMove, onDelete, onRetry, onVerify }) {
  if (files.length === 0 && folders.length === 0) {
    return <div className="empty">This folder is empty. Drop files here or use Upload.</div>;
  }
  const arrow = (k) => (sort === k ? (order === "asc" ? " ▲" : " ▼") : "");
  return (
    <table className="files">
      <thead>
        <tr>
          {COLS.map(([k, label]) => (
            <th key={k} aria-sort={sort === k ? (order === "asc" ? "ascending" : "descending") : "none"}>
              <button className="th-btn" onClick={() => onSort(k)}>{label}{arrow(k)}</button>
            </th>
          ))}
          <th>Stored as</th>
          <th><span className="sr">Actions</span></th>
        </tr>
      </thead>
      <tbody>
        {folders.map((name) => (
          <tr key={`d:${name}`}>
            <td colSpan={5}><button className="folder-link" onClick={() => onOpenFolder(name)}><span className="kind folder">dir</span>{name}</button></td>
          </tr>
        ))}
        {files.map((f) => {
          const ready = f.status === "complete";
          const saved = f.size > 0 && f.stored_bytes > 0 && f.stored_bytes < f.size ? Math.round(100 - (100 * f.stored_bytes) / f.size) : 0;
          return (
            <tr key={f.id}>
              <td>
                <div className="name-cell">
                  <span className="kind">{(f.ext || "file").slice(0, 4)}</span>
                  <div className="min0">
                    {ready && previewKind(f.mime) ? <button className="file-link ellipsis" onClick={() => onPreview(f)}>{f.name}</button> : <span className="ellipsis">{f.name}</span>}
                    {f.status === "uploading" && <div className="small muted">Storing across your accounts… {Math.round(f.progress)}%</div>}
                    {f.status === "failed" && <div className="small error">{f.error || "Upload failed"}</div>}
                  </div>
                </div>
              </td>
              <td className="num">{fmtBytes(f.size)}</td>
              <td>{fmtDate(f.created_at)}</td>
              <td className="muted small">{ready ? (saved ? `${fmtBytes(f.stored_bytes)} (${saved}% smaller)` : fmtBytes(f.stored_bytes)) : "—"}</td>
              <td>
                <div className="actions">
                  {ready && <a className="link" href={mediaUrl(f.id, "download")}>Download</a>}
                  {ready && <button className="link" onClick={() => onVerify(f)}>Verify</button>}
                  {f.status === "failed" && <button className="link" onClick={() => onRetry(f)}>Retry</button>}
                  <button className="link" onClick={() => onRename(f)}>Rename</button>
                  <button className="link" onClick={() => onMove(f)}>Move</button>
                  <button className="link danger-text" onClick={() => onDelete(f)}>Delete</button>
                </div>
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
