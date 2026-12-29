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

export function browseTitles({ format, demographic, genre, story, provider, sort } = {}) {
  const params = new URLSearchParams();
  if (format) params.set("format", format);
  if (demographic) params.set("demographic", demographic);
  if (genre) params.set("genre", genre);
  if (story) params.set("story", story);
  if (provider) params.set("provider", provider);
  if (sort && sort !== "popularity") params.set("sort", sort);
  const query = params.toString();
  return api.get(`/api/catalog/browse${query ? `?${query}` : ""}`);
}

export function searchTitles(query, genre, freeOnly) {
  const params = new URLSearchParams();
  if (query) params.set("q", query);
  if (genre) params.set("genre", genre);
  if (freeOnly) params.set("free", "true");
  params.set("limit", "60");
  return api.get(`/api/catalog/search?${params.toString()}`);
}

// One rail landing: Movies, Shows or Anime. The server decides which shelves
// the catalogue can fill and sends only those, so the page renders whatever
// arrives instead of knowing what a "mood rail" is.
export function fetchRail(kind) {
  return api.get(`/api/catalog/rail/${kind}`);
}

// Collections: the franchises in the catalogue, derived server-side from the
// titles themselves.
export function fetchCollections() {
  return api.get("/api/catalog/collections");
}

export function fetchCollection(key) {
  return api.get(`/api/catalog/collections/${encodeURIComponent(key)}`);
}

export function fetchGenres() {
  return api.get("/api/catalog/genres");
}
// The airing calendar: which episodes of the catalogue air in the next `days`
// days, already converted to IST by the server.
export function fetchAiring(days = 7) {
  return api.get(`/api/catalog/airing?days=${days}`);
}
