// src/api/assistant.js
//
// React concept: this is not a component and not a hook - just two functions
// that talk to the API. The hook below uses them, the page uses the hook.
import { api } from "./client";

// POST because the question is not a URL you would want in a share link or a
// server log; it also keeps very long questions out of the query string.
export function askKitsune(query, sessionId) {
  return api.post("/api/assistant/ask", { query, session_id: sessionId });
}

export function fetchAssistantStatus() {
  return api.get("/api/assistant/status");
}
