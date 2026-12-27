// src/api/catalog.js
//
// One function per endpoint. Each returns a Promise because the function is
// async, and `await` inside the component gets the parsed JSON.
import { api } from "./client";

export function fetchHome() {
  return api.get("/api/catalog/home");
}

export function fetchTitle(slug) {
  return api.get(`/api/catalog/titles/${slug}`);
}

export function searchTitles(query, genre, freeOnly) {
  const params = new URLSearchParams();
  if (query) params.set("q", query);
  if (genre) params.set("genre", genre);
  if (freeOnly) params.set("free", "true");
  params.set("limit", "60");
  return api.get(`/api/catalog/search?${params.toString()}`);
}

export function fetchGenres() {
  return api.get("/api/catalog/genres");
}
