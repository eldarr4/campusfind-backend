// Small wrapper around fetch for the CampusFind REST API.
const BASE = import.meta.env.VITE_API_URL || "";

export class ApiError extends Error {
  constructor(status, code, message, details) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details || [];
  }
  fieldErrors() {
    return Object.fromEntries(this.details.map((d) => [d.field, d.message]));
  }
}

let token = localStorage.getItem("cf_token");
let onUnauthorized = () => {};

export function setToken(value) {
  token = value;
  if (value) localStorage.setItem("cf_token", value);
  else localStorage.removeItem("cf_token");
}
export const getToken = () => token;
export const setUnauthorizedHandler = (fn) => (onUnauthorized = fn);
export const assetUrl = (path) => (path ? `${BASE}${path}` : null);

export async function api(path, { method = "GET", body, query, form } = {}) {
  const url = new URL(`${BASE}/api/v1${path}`, window.location.origin);
  if (query) {
    Object.entries(query).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, v);
    });
  }
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let res;
  try {
    res = await fetch(url, { method, headers, body: form ?? (body !== undefined ? JSON.stringify(body) : undefined) });
  } catch {
    throw new ApiError(0, "NETWORK", "Can't reach the CampusFind server. Check that the backend is running.");
  }
  const json = await res.json().catch(() => null);
  if (!res.ok || !json?.success) {
    const err = json?.error || {};
    if (res.status === 401 && path !== "/auth/login") onUnauthorized();
    throw new ApiError(res.status, err.code || "ERROR", err.message || `Request failed (${res.status}).`, err.details);
  }
  return json;
}
