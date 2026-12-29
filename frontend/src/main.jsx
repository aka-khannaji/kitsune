// src/main.jsx
//
// The entry file. React 18 mounts the tree with createRoot, BrowserRouter turns
// the URL into routes, AuthProvider wraps the app so every component can read
// the logged-in user from context, and Provider hands every component the Redux
// store (watchlist + ratings). The GraphQL client is not here on purpose: it is
// loaded with the title route (see App.jsx), so the home page never downloads it.
import React from "react";
import ReactDOM from "react-dom/client";
import { Provider } from "react-redux";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { AuthProvider } from "./hooks/useAuth";
import { store } from "./store/store";
import "./styles/app.css";
import "./styles/shell.css";

// ?theme=leaf|sumi|ember lets you compare the three visual directions without a rebuild.
const theme = new URLSearchParams(window.location.search).get("theme");
if (theme) document.documentElement.dataset.theme = theme;

// index.html ships a plain-HTML shell so the first paint happens before this
// bundle parses. Once React has painted the real app, the shell is removed.
const root = ReactDOM.createRoot(document.getElementById("root"));
requestAnimationFrame(() => document.getElementById("shell")?.remove());

root.render(
  <React.StrictMode>
      <Provider store={store}>
        <BrowserRouter>
          <AuthProvider>
            <App />
          </AuthProvider>
        </BrowserRouter>
      </Provider>
  </React.StrictMode>
);
