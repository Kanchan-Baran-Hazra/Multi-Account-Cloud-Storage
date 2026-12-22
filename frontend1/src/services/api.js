const BASE = "/api";
let token = localStorage.getItem("mcs_token") || "";
let onUnauthorized = () => {};

export const getToken = () => token;
export function setToken(t) {
  token = t || "";
  if (token) localStorage.setItem("mcs_token", token);
  else localStorage.removeItem("mcs_token");
}
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn; };

async function request(path, { method = "GET", json } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  let body;
  if (json !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(json); }
  const res = await fetch(BASE + path, { method, headers, body });
  if (res.status === 401 && token) onUnauthorized();
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
}

async function errorMessage(res) {
  try {
    const d = await res.json();
    return typeof d.detail === "string" ? d.detail : JSON.stringify(d.detail);
  } catch {
    return res.statusText || `Request failed (${res.status})`;
  }
}

const qs = (o) => new URLSearchParams(Object.entries(o).filter(([, v]) => v !== undefined && v !== null && v !== "")).toString();

// Browser media elements cannot send headers, so media URLs carry the token in the query string.
export const mediaUrl = (id, kind) => `${BASE}/files/${id}/${kind}?token=${encodeURIComponent(token)}`;

export const api = {
  login: (email, password) => request("/auth/login", { method: "POST", json: { email, password } }),
  register: (email, password) => request("/auth/register", { method: "POST", json: { email, password } }),
  me: () => request("/auth/me"),

  summary: (refresh = false) => request(`/storage/summary${refresh ? "?refresh=true" : ""}`),
  accounts: () => request("/accounts"),
  connectGoogle: () => request("/accounts/connect"),
  addLocalAccount: (name, quota_mb) => request("/accounts/local", { method: "POST", json: { name, quota_mb } }),
  refreshAccount: (id) => request(`/accounts/${id}/refresh`, { method: "POST" }),
  removeAccount: (id, force = false) => request(`/accounts/${id}?force=${force}`, { method: "DELETE" }),

  files: (params) => request(`/files?${qs(params)}`),
  file: (id) => request(`/files/${id}`),
  renameFile: (id, patch) => request(`/files/${id}`, { method: "PATCH", json: patch }),
  deleteFile: (id) => request(`/files/${id}`, { method: "DELETE" }),
  verifyFile: (id) => request(`/files/${id}/verify`, { method: "POST" }),
  retryFile: (id) => request(`/files/${id}/retry`, { method: "POST" }),
  createFolder: (path) => request("/files/folders", { method: "POST", json: { path } }),

  // XMLHttpRequest instead of fetch so we get upload progress events.
  upload(file, folder, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${BASE}/files/upload`);
      if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((100 * e.loaded) / e.total));
      xhr.onload = () => {
        let data = {};
        try { data = JSON.parse(xhr.responseText); } catch { /* ignore */ }
        if (xhr.status >= 200 && xhr.status < 300) resolve(data);
        else reject(new Error(typeof data.detail === "string" ? data.detail : `Upload failed (${xhr.status})`));
      };
      xhr.onerror = () => reject(new Error("Network error while uploading"));
      const form = new FormData();
      form.append("file", file);
      form.append("folder", folder);
      xhr.send(form);
    });
  },
};
