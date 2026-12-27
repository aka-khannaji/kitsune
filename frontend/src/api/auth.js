// src/api/auth.js
import { api } from "./client";

export function login(email, password) {
  return api.post("/api/auth/login", { email, password });
}

export function register({ email, username, displayName, password }) {
  return api.post("/api/auth/register", {
    email,
    username,
    display_name: displayName,
    password,
  });
}

export function fetchMe() {
  return api.get("/api/auth/me");
}
