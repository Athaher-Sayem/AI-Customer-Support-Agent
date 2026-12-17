import { Navigate, Route, Routes } from "react-router-dom";
import { Loader2 } from "lucide-react";
import AppShell from "@/components/AppShell";
import { useAuth } from "@/lib/auth";
import { BusinessProvider } from "@/lib/business";
import LoginPage from "@/pages/LoginPage";
import HomePage from "@/pages/HomePage";
import InboxPage from "@/pages/InboxPage";
import KnowledgeGapsPage from "@/pages/KnowledgeGapsPage";
import KnowledgePage from "@/pages/KnowledgePage";
import AnalyticsPage from "@/pages/AnalyticsPage";
import PlaceholderPage from "@/pages/PlaceholderPage";

function ProtectedLayout() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas text-ink-muted">
        <Loader2 aria-hidden="true" className="h-6 w-6 animate-spin" />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return (
    <BusinessProvider>
      <AppShell />
    </BusinessProvider>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedLayout />}>
        <Route index element={<HomePage />} />
        <Route path="inbox" element={<InboxPage />} />
        <Route path="conversations" element={<InboxPage />} />
        <Route path="knowledge" element={<KnowledgePage />} />
        <Route path="knowledge-gaps" element={<KnowledgeGapsPage />} />
        <Route path="analytics" element={<AnalyticsPage />} />
        <Route
          path="connections"
          element={<PlaceholderPage titleKey="connections" bodyKey="connectionsPlaceholder" />}
        />
        <Route
          path="settings"
          element={<PlaceholderPage titleKey="settings" bodyKey="settingsPlaceholder" />}
        />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
