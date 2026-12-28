// src/main.jsx
//
// The entry file. React 18 mounts the tree with createRoot, BrowserRouter turns
// the URL into routes, AuthProvider wraps the app so every component can read
// the logged-in user from context, Provider hands every component the Redux
// store (watchlist + ratings), and ApolloProvider hands out the GraphQL client.
// Two data layers on purpose: GraphQL for catalogue reads, Redux for the one
// piece of state that many components share.
import React from "react";
import ReactDOM from "react-dom/client";
import { ApolloProvider } from "@apollo/client/react";
import { Provider } from "react-redux";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { AuthProvider } from "./hooks/useAuth";
import { apolloClient } from "./graphql/client";
import { store } from "./store/store";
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
    <ApolloProvider client={apolloClient}>
      <Provider store={store}>
        <BrowserRouter>
          <AuthProvider>
            <App />
          </AuthProvider>
        </BrowserRouter>
      </Provider>
    </ApolloProvider>
  </React.StrictMode>
);
