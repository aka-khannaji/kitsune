// src/api/client.js
//
// React concept: plain functions, no framework.
// This module is NOT a component and NOT a hook. It is just JavaScript that
// knows two things: where the API lives, and how to attach the login token.
// Keeping fetch calls here means components never build URLs themselves.

const TOKEN_KEY = "kitsune.token";

// When the app is served by the API itself this stays empty and every call is
// same-origin. Set VITE_API_BASE at build time if you host the frontend
// somewhere else (for example https://kitsune-api.onrender.com).
export const API_BASE = import.meta.env.VITE_API_BASE || "";

export function getToken() {
  return window.localStorage.getItem(TOKEN_KEY);
}

export function saveToken(token) {
  if (token) window.localStorage.setItem(TOKEN_KEY, token);
  else window.localStorage.removeItem(TOKEN_KEY);
}

// A small error type so a component can tell "wrong password" (401) apart from
// "the server is down" (network error).
export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.body !== undefined) headers["Content-Type"] = "application/json";

  const response = await fetch(`${API_BASE}${path}`, {
    method: options.method || "GET",
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  });

  if (response.status === 204) return null;

  const text = await response.text();
  const data = text ? JSON.parse(text) : null;

  if (!response.ok) {
    const detail = data && data.detail;
    const message =
      typeof detail === "string" ? detail : detail && detail.message ? detail.message : "Request failed";
    throw new ApiError(message, response.status);
  }
  return data;
}

export const api = {
  get: (path) => request(path),
  post: (path, body, extraHeaders) =>
    request(path, { method: "POST", body, headers: extraHeaders }),
  put: (path, body) => request(path, { method: "PUT", body }),
  delete: (path) => request(path, { method: "DELETE" }),
};

// Images come from the API's /media mount, so a poster filename becomes a URL.
export function mediaUrl(filename) {
  if (!filename) return null;
  return filename.startsWith("http") ? filename : `${API_BASE}${filename}`;
}
