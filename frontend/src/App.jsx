// src/App.jsx
//
// React concepts:
//   useState           -> whether the sign-in modal is open
//   react-router       -> <Routes> picks a page component from the URL
//   AuthProvider       -> wraps everything so useAuth() works anywhere below
//
// The sign-in modal lives at this level because three different pages can ask
// for it. They receive one function, onNeedAuth, as a prop.
import { Suspense, lazy, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Route, Routes, useLocation } from "react-router-dom";
import { NavBar } from "./components/NavBar";
import { TabBar } from "./components/TabBar";
import { Footer } from "./components/Footer";
import { LiveActivity } from "./components/LiveActivity";
import { OfflineBanner } from "./components/OfflineBanner";
import { UpdateToast } from "./components/UpdateToast";
import { ScrollToTop } from "./components/ScrollToTop";
import { prefersReducedMotion } from "./hooks/useViewTransition";
import { AuthPanel } from "./components/AuthPanel";
import { SettingsModal } from "./components/SettingsModal";
import { applyPrefs, readPrefs } from "./settings/prefs";
import { HomePage } from "./pages/HomePage";
import { BrowsePage } from "./pages/BrowsePage";
import { AiringPage } from "./pages/AiringPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { SearchPage } from "./pages/SearchPage";
import { MyListPage } from "./pages/MyListPage";
import { MangaChat } from "./pages/MangaChat";
import { RailPage } from "./pages/RailPage";
import { HistoryPage } from "./pages/HistoryPage";
import { CollectionsPage } from "./pages/CollectionsPage";
import { CollectionPage } from "./pages/CollectionPage";
import { useAuth } from "./hooks/useAuth";

// React concept: lazy() keeps a route out of the main bundle. React downloads
// the file the first time the route renders, and Suspense says what to show
// while it arrives. Only the title page uses GraphQL, so only this route pulls
// Apollo in.
const TitlePageRoute = lazy(() => import("./pages/TitlePageRoute"));
// The player page reads a title too, and that path pulls in Apollo. Keeping it
// lazy keeps the graph client out of the first download, the same reason the
// title page is lazy.
const PlayerPageRoute = lazy(() => import("./pages/PlayerPageRoute"));

// The tab title. The server writes the same titles into the HTML for crawlers
// (backend/app/meta.py); this keeps the tab honest after a client-side
// navigation, which never reloads the document.
const ROUTE_TITLES = {
  "/": "Kitsune - anime streaming",
  "/movie": "Movies - Kitsune",
  "/tv": "Shows - Kitsune",
  "/anime": "All anime - Kitsune",
  "/browse": "Browse anime by category - Kitsune",
  "/airing": "This week's anime episodes - Kitsune",
  "/search": "Search anime - Kitsune",
  "/ask": "Ask Kitsune - describe what you want to watch",
  "/my-list": "My list - Kitsune",
  "/history": "Watch history - Kitsune",
  "/collections": "Watch in order - Kitsune collections",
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
  const [settingsOpen, setSettingsOpen] = useState(false);
  // Preferences are a class and a data attribute on <html>, so the CSS can read
  // them without every component subscribing to them.
  useEffect(() => {
    applyPrefs(readPrefs());
  }, []);
  const { signIn } = useAuth();
  const location = useLocation();
  // The route that is actually on screen. It lags behind `location` for the
  // length of one cross-fade, so the outgoing page can be snapshotted before
  // the incoming one replaces it.
  const [shownLocation, setShownLocation] = useState(location);
  const transitioning = useRef(false);

  useEffect(() => {
    if (location.pathname === shownLocation.pathname && location.search === shownLocation.search) return;
    const canAnimate = typeof document.startViewTransition === "function" && !prefersReducedMotion();
    if (!canAnimate || transitioning.current) {
      setShownLocation(location);
      return;
    }
    transitioning.current = true;
    const transition = document.startViewTransition(() => {
      flushSync(() => setShownLocation(location));
    });
    transition.finished.finally(() => {
      transitioning.current = false;
    });
  }, [location, shownLocation.pathname, shownLocation.search]);

  const onNeedAuth = () => setAuthOpen(true);

  return (
    <div className="app">
      <RouteTitle />
      <ScrollToTop />
      <OfflineBanner />
      <NavBar onOpenAuth={onNeedAuth} onOpenSettings={() => setSettingsOpen(true)} />

      <div className="route-fade" key={shownLocation.pathname}>
      <Routes location={shownLocation}>
        <Route path="/" element={<HomePage onNeedAuth={onNeedAuth} />} />
        <Route
          path="/title/:slug"
          element={
            <Suspense fallback={<div className="page-loading">Loading…</div>}>
              <TitlePageRoute onNeedAuth={onNeedAuth} />
            </Suspense>
          }
        />
        <Route path="/movie" element={<RailPage kind="movie" onNeedAuth={onNeedAuth} />} />
        <Route path="/tv" element={<RailPage kind="tv" onNeedAuth={onNeedAuth} />} />
        <Route path="/anime" element={<RailPage kind="anime" onNeedAuth={onNeedAuth} />} />
        <Route path="/history" element={<HistoryPage onNeedAuth={onNeedAuth} />} />
        <Route
          path="/watch/:slug"
          element={
            <Suspense fallback={<div className="page-loading">Loading…</div>}>
              <PlayerPageRoute />
            </Suspense>
          }
        />
        <Route path="/collections" element={<CollectionsPage />} />
        <Route path="/collection/:key" element={<CollectionPage onNeedAuth={onNeedAuth} />} />
        <Route path="/browse" element={<BrowsePage onNeedAuth={onNeedAuth} />} />
        <Route path="/airing" element={<AiringPage />} />
        <Route path="/search" element={<SearchPage onNeedAuth={onNeedAuth} />} />
        <Route path="/my-list" element={<MyListPage onNeedAuth={onNeedAuth} />} />
        <Route path="/ask" element={<MangaChat />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
      </div>

      <Footer />
      <TabBar />
      <LiveActivity />
      <UpdateToast />

      {authOpen && <AuthPanel onClose={() => setAuthOpen(false)} onSuccess={signIn} />}
      {settingsOpen && <SettingsModal onClose={() => setSettingsOpen(false)} />}
    </div>
  );
}

export default App;
