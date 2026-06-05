import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { AppProvider } from "./contexts/AppContext";
import { AuthPage } from "./components/auth/AuthPage";
import { MainLayout } from "./layouts/MainLayout";

function AppContent() {
  const { token, me, loading } = useAuth();

  if (loading) {
    return (
      <div className="loading-screen">
        <div className="loading-spinner" />
        <p>加载中...</p>
      </div>
    );
  }

  if (!token || !me) {
    return <AuthPage />;
  }

  return <MainLayout />;
}

export function App() {
  return (
    <AuthProvider>
      <AppProvider>
        <AppContent />
      </AppProvider>
    </AuthProvider>
  );
}
