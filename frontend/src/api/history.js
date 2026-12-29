// src/api/history.js
//
// Watch history. A history entry is written when a title page opens and again
// when the trailer starts, so the home page's Continue watching rail and the
// /history page both follow what someone actually reached for.
//
// These calls are best effort: a failed history write must never show an error
// over a page someone is reading, so callers swallow the rejection.
import { api } from "./client";

export function fetchHistory() {
  return api.get("/api/community/history");
}

export function recordHistory(titleId, body = {}) {
  return api.post(`/api/community/history/${titleId}`, body);
}

export function forgetHistory(titleId) {
  return api.delete(`/api/community/history/${titleId}`);
}
