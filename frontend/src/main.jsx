// src/main.jsx
//
// The entry file. React 18 mounts the tree with createRoot, BrowserRouter turns
// the URL into routes, and AuthProvider wraps the app so every component can
// read the logged-in user from context.
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { AuthProvider } from "./hooks/useAuth";
import "./styles/app.css";

// ?theme=leaf|sumi|ember lets you compare the three visual directions without a rebuild.
const theme = new URLSearchParams(window.location.search).get("theme");
if (theme) document.documentElement.dataset.theme = theme;

// index.html ships a plain-HTML shell so the first paint happens before this
// bundle parses. Once React has painted the real app, the shell is removed.
const root = ReactDOM.createRoot(document.getElementById("root"));
requestAnimationFrame(() => document.getElementById("shell")?.remove());

root.render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <App />
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>
);
