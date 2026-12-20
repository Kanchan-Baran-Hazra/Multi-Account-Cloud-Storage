import { useEffect, useState } from "react";
import { mediaUrl } from "../services/api.js";
import { fmtBytes, previewKind } from "../services/format.js";
import VideoPlayer from "./VideoPlayer.jsx";

export default function PreviewModal({ file, onClose }) {
  const kind = previewKind(file.mime);
  const [text, setText] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  useEffect(() => {
    if (kind !== "text") return;
    fetch(mediaUrl(file.id, "preview"))
      .then((r) => (r.ok ? r.text() : r.json().then((d) => Promise.reject(new Error(d.detail)))))
      .then(setText)
      .catch((e) => setError(e.message));
  }, [file.id, kind]);

  return (
    <div className="modal-back" onClick={onClose}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={`Preview of ${file.name}`} onClick={(e) => e.stopPropagation()}>
        <header>
          <div className="grow"><h3 className="ellipsis">{file.name}</h3><div className="muted small">{fmtBytes(file.size)}</div></div>
          <a className="btn" href={mediaUrl(file.id, "download")}>Download</a>
          <button className="btn" onClick={onClose}>Close</button>
        </header>
        <div className="modal-body">
          {kind === "image" && <img src={mediaUrl(file.id, "preview")} alt={file.name} />}
          {kind === "video" && <VideoPlayer file={file} />}
          {kind === "audio" && <VideoPlayer file={file} audio />}
          {kind === "pdf" && <iframe title={file.name} src={mediaUrl(file.id, "preview")} />}
          {kind === "text" && (error ? <p className="error">{error}</p> : <pre>{text ?? "Loading…"}</pre>)}
        </div>
      </div>
    </div>
  );
}
