// src/App.jsx
//
// React concepts:
//   useState           -> whether the sign-in modal is open
//   react-router       -> <Routes> picks a page component from the URL
//   AuthProvider       -> wraps everything so useAuth() works anywhere below
//
// The sign-in modal lives at this level because three different pages can ask
// for it. They receive one function, onNeedAuth, as a prop.
import { useEffect, useState } from "react";
import { Route, Routes, useLocation } from "react-router-dom";
import { NavBar } from "./components/NavBar";
import { TabBar } from "./components/TabBar";
import { Footer } from "./components/Footer";
import { LiveActivity } from "./components/LiveActivity";
import { OfflineBanner } from "./components/OfflineBanner";
import { UpdateToast } from "./components/UpdateToast";
import { AuthPanel } from "./components/AuthPanel";
import { HomePage } from "./pages/HomePage";
import { TitlePage } from "./pages/TitlePage";
import { BrowsePage } from "./pages/BrowsePage";
import { AiringPage } from "./pages/AiringPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { SearchPage } from "./pages/SearchPage";
import { MyListPage } from "./pages/MyListPage";
import { AskPage } from "./pages/AskPage";
import { useAuth } from "./hooks/useAuth";

// The tab title. The server writes the same titles into the HTML for crawlers
// (backend/app/meta.py); this keeps the tab honest after a client-side
// navigation, which never reloads the document.
const ROUTE_TITLES = {
  "/": "Kitsune - anime streaming",
  "/browse": "Browse anime by category - Kitsune",
  "/airing": "This week's anime episodes - Kitsune",
  "/search": "Search anime - Kitsune",
  "/ask": "Ask Kitsune - describe what you want to watch",
  "/my-list": "My list - Kitsune",
};

function RouteTitle() {
  const { pathname } = useLocation();
  useEffect(() => {
    const title = ROUTE_TITLES[pathname];
    if (title) document.title = title;
  }, [pathname]);
  return null;
}

function App() {
  const [authOpen, setAuthOpen] = useState(false);
  const { signIn } = useAuth();

  const onNeedAuth = () => setAuthOpen(true);

  return (
    <div className="app">
      <RouteTitle />
      <OfflineBanner />
      <NavBar onOpenAuth={onNeedAuth} />

      <Routes>
        <Route path="/" element={<HomePage onNeedAuth={onNeedAuth} />} />
        <Route path="/title/:slug" element={<TitlePage onNeedAuth={onNeedAuth} />} />
        <Route path="/browse" element={<BrowsePage onNeedAuth={onNeedAuth} />} />
        <Route path="/airing" element={<AiringPage />} />
        <Route path="/search" element={<SearchPage onNeedAuth={onNeedAuth} />} />
        <Route path="/my-list" element={<MyListPage onNeedAuth={onNeedAuth} />} />
        <Route path="/ask" element={<AskPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>

      <Footer />
      <TabBar />
      <LiveActivity />
      <UpdateToast />

      {authOpen && <AuthPanel onClose={() => setAuthOpen(false)} onSuccess={signIn} />}
    </div>
  );
}

export default App;
