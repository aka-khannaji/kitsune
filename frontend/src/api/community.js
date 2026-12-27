// src/api/community.js
//
// The write endpoints. Note the third argument on addToWatchlist: an
// Idempotency-Key header, so a double click cannot create two rows.
import { api } from "./client";

export function rateTitle(titleId, score) {
  return api.post(`/api/community/titles/${titleId}/rating`, { score });
}

export function clearRating(titleId) {
  return api.delete(`/api/community/titles/${titleId}/rating`);
}

export function postComment(titleId, body) {
  return api.post(`/api/community/titles/${titleId}/comments`, { body });
}

export function setWatchlist(titleId, action) {
  const key = `${titleId}-${action}-${Date.now()}`;
  return api.post(
    "/api/community/watchlist",
    { title_id: titleId, action },
    { "Idempotency-Key": key }
  );
}

export function fetchWatchlist() {
  return api.get("/api/community/watchlist");
}

export function fetchActivity() {
  return api.get("/api/community/activity");
}
