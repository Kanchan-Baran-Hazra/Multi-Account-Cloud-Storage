import { useCallback, useEffect, useRef, useState } from "react";
import FileTable from "../components/FileTable.jsx";
import PreviewModal from "../components/PreviewModal.jsx";
import UploadPanel from "../components/UploadPanel.jsx";
import usePolling from "../hooks/usePolling.js";
import { api } from "../services/api.js";

export default function FilesPage({ notify }) {
  const [folder, setFolder] = useState("/");
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState("created_at");
  const [order, setOrder] = useState("desc");
  const [data, setData] = useState({ files: [], folders: [] });
  const [loaded, setLoaded] = useState(false);
  const [preview, setPreview] = useState(null);
  const [uploads, setUploads] = useState([]);
  const [dragging, setDragging] = useState(false);
  const input = useRef(null);

  useEffect(() => { const t = setTimeout(() => setSearch(q), 250); return () => clearTimeout(t); }, [q]);

  const load = useCallback(() =>
    api.files({ folder, q: search, sort, order }).then((d) => { setData(d); setLoaded(true); }).catch((e) => notify(e.message, true)),
  [folder, search, sort, order, notify]);
  useEffect(() => { load(); }, [load]);
  usePolling(load, 1500, data.files.some((f) => f.status === "uploading"));

  const patchUpload = (key, patch) => setUploads((u) => u.map((x) => (x.key === key ? { ...x, ...patch } : x)));

  const upload = async (list) => {
    for (const file of Array.from(list)) {
      const key = `${Date.now()}-${Math.random()}`;
      setUploads((u) => [...u, { key, name: file.name, percent: 0 }]);
      try {
        const res = await api.upload(file, folder, (percent) => patchUpload(key, { percent }));
        patchUpload(key, { percent: 100, note: res.deduplicated ? "Already stored; not uploaded again" : "Sent. Now storing across your accounts" });
        await load();
      } catch (e) {
        patchUpload(key, { error: e.message });
      }
    }
  };

  const onSort = (k) => { if (k === sort) setOrder(order === "asc" ? "desc" : "asc"); else { setSort(k); setOrder(k === "name" ? "asc" : "desc"); } };
  const act = async (fn, okMsg) => { try { await fn(); if (okMsg) notify(okMsg); await load(); } catch (e) { notify(e.message, true); } };

  const rename = (f) => { const name = window.prompt("New name", f.name); if (name && name !== f.name) act(() => api.renameFile(f.id, { name }), "Renamed."); };
  const move = (f) => { const to = window.prompt("Move to folder (for example /Photos/2026)", f.folder); if (to != null && to !== f.folder) act(() => api.renameFile(f.id, { folder: to }), "Moved."); };
  const remove = (f) => { if (window.confirm(`Delete ${f.name}? It is removed from every connected account.`)) act(() => api.deleteFile(f.id), "Deleted."); };
  const verify = (f) => act(async () => { const r = await api.verifyFile(f.id); notify(r.ok ? `${f.name} is intact.` : `Problem with ${f.name}: ${r.error}`, !r.ok); });
  const newFolder = () => {
    const name = window.prompt("Folder name");
    if (name) act(() => api.createFolder(`${folder === "/" ? "" : folder}/${name}`).then(() => setFolder(`${folder === "/" ? "" : folder}/${name.replace(/^\/+|\/+$/g, "")}`)));
  };

  const crumbs = folder === "/" ? [] : folder.split("/").filter(Boolean);
  const goCrumb = (i) => setFolder(i < 0 ? "/" : "/" + crumbs.slice(0, i + 1).join("/"));

  return (
    <div onDragOver={(e) => { e.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)}
         onDrop={(e) => { e.preventDefault(); setDragging(false); upload(e.dataTransfer.files); }} className={dragging ? "drop on" : "drop"}>
      <div className="page-head">
        <h1>Files</h1>
        <div className="row gap">
          <button className="btn" onClick={newFolder}>New folder</button>
          <button className="btn primary" onClick={() => input.current.click()}>Upload files</button>
          <input ref={input} type="file" multiple hidden onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
        </div>
      </div>

      <div className="toolbar">
        <nav className="crumbs" aria-label="Folder">
          <button className="link" onClick={() => goCrumb(-1)}>All files</button>
          {crumbs.map((c, i) => <span key={i}> / <button className="link" onClick={() => goCrumb(i)}>{c}</button></span>)}
        </nav>
        <input className="search" type="search" placeholder="Search all files" aria-label="Search files" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>

      <UploadPanel items={uploads} onDismiss={(key) => setUploads((u) => u.filter((x) => x.key !== key))} />

      {!loaded ? <p className="muted">Loading…</p> : (
        <div className="card flush">
          <FileTable files={data.files} folders={data.folders} sort={sort} order={order} onSort={onSort}
                     onOpenFolder={(n) => setFolder(`${folder === "/" ? "" : folder}/${n}`)} onPreview={setPreview}
                     onRename={rename} onMove={move} onDelete={remove}
                     onRetry={(f) => act(() => api.retryFile(f.id), "Resuming upload.")} onVerify={verify} />
        </div>
      )}
      {preview && <PreviewModal file={preview} onClose={() => setPreview(null)} />}
    </div>
  );
}
