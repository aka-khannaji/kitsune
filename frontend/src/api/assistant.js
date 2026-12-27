// src/api/assistant.js
//
// Two functions: one plain request (used by nothing in the UI now, kept because
// it is the simplest way to test the endpoint by hand) and one streaming call.
//
// React concept: none. This is plain JavaScript that knows how to talk to the
// API; the hook above it turns the events into state.
import { API_BASE, ApiError, getToken } from "./client";

export function askKitsune(query, sessionId) {
  return fetch(`${API_BASE}/api/assistant/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, session_id: sessionId }),
  }).then(async (response) => {
    const data = await response.json();
    if (!response.ok) throw new ApiError(data.detail || "Request failed", response.status);
    return data;
  });
}

export function fetchAssistantStatus() {
  return fetch(`${API_BASE}/api/assistant/status`)
    .then((response) => response.json())
    .catch(() => null);
}

// Streams the answer. The server sends Server-Sent Events, which are just lines
// of "data: {...}" on one long response. We read the body with a ReadableStream,
// keep a buffer for partial lines, and call onEvent for every complete event.
export async function streamKitsune(query, sessionId, onEvent) {
  const headers = { "Content-Type": "application/json", Accept: "text/event-stream" };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`${API_BASE}/api/assistant/stream`, {
    method: "POST",
    headers,
    body: JSON.stringify({ query, session_id: sessionId }),
  });

  if (!response.ok) {
    let detail = "The assistant could not answer just now.";
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch (error) {
      // keep the default message
    }
    throw new ApiError(detail, response.status);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    // Events are separated by a blank line.
    let split = buffer.indexOf("\n\n");
    while (split !== -1) {
      const frame = buffer.slice(0, split);
      buffer = buffer.slice(split + 2);
      for (const line of frame.split("\n")) {
        if (!line.startsWith("data: ")) continue;
        try {
          onEvent(JSON.parse(line.slice(6)));
        } catch (error) {
          // a malformed frame is skipped rather than breaking the whole answer
        }
      }
      split = buffer.indexOf("\n\n");
    }
  }
}
