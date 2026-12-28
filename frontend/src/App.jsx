// src/App.jsx
//
// React concepts:
//   useState           -> whether the sign-in modal is open
//   react-router       -> <Routes> picks a page component from the URL
//   AuthProvider       -> wraps everything so useAuth() works anywhere below
//
// The sign-in modal lives at this level because three different pages can ask
// for it. They receive one function, onNeedAuth, as a prop.
import { useState } from "react";
import { Route, Routes } from "react-router-dom";
import { NavBar } from "./components/NavBar";
import { Footer } from "./components/Footer";
import { LiveActivity } from "./components/LiveActivity";
import { AuthPanel } from "./components/AuthPanel";
import { HomePage } from "./pages/HomePage";
import { TitlePage } from "./pages/TitlePage";
import { BrowsePage } from "./pages/BrowsePage";
import { SearchPage } from "./pages/SearchPage";
import { MyListPage } from "./pages/MyListPage";
import { AskPage } from "./pages/AskPage";
import { useAuth } from "./hooks/useAuth";

function App() {
  const [authOpen, setAuthOpen] = useState(false);
  const { signIn } = useAuth();

  const onNeedAuth = () => setAuthOpen(true);

  return (
    <div className="app">
      <NavBar onOpenAuth={onNeedAuth} />

      <Routes>
        <Route path="/" element={<HomePage onNeedAuth={onNeedAuth} />} />
        <Route path="/title/:slug" element={<TitlePage onNeedAuth={onNeedAuth} />} />
        <Route path="/browse" element={<BrowsePage onNeedAuth={onNeedAuth} />} />
        <Route path="/search" element={<SearchPage onNeedAuth={onNeedAuth} />} />
        <Route path="/my-list" element={<MyListPage onNeedAuth={onNeedAuth} />} />
        <Route path="/ask" element={<AskPage />} />
        <Route path="*" element={<HomePage onNeedAuth={onNeedAuth} />} />
      </Routes>

      <Footer />
      <LiveActivity />

      {authOpen && <AuthPanel onClose={() => setAuthOpen(false)} onSuccess={signIn} />}
    </div>
  );
}

export default App;
