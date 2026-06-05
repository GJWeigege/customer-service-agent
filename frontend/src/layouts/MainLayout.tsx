import { useEffect } from "react";
import { useAuth, usePermissions } from "../contexts/AuthContext";
import { useApp } from "../contexts/AppContext";
import type { AppTab } from "../types";
import { useSessions } from "../hooks/useSessions";
import { Header } from "../components/layout/Header";
import { Sidebar } from "../components/layout/Sidebar";
import { ChatPage } from "../pages/ChatPage";
import { KnowledgePage } from "../pages/KnowledgePage";
import { UsersPage } from "../pages/UsersPage";
import { AgentRunsPage } from "../pages/AgentRunsPage";
import { HandoffPage } from "../pages/HandoffPage";

export function MainLayout() {
  const { me } = useAuth();
  const { canManageUsers, canSendChat, canManageHandoff, canViewKnowledge, canViewObservability } =
    usePermissions();
  const { tab, setTab, error, clearError } = useApp();
  const chat = useSessions();

  useEffect(() => {
    const tabAllowed: Record<AppTab, boolean> = {
      chat: true,
      knowledge: canViewKnowledge,
      users: canManageUsers,
      "agent-runs": canViewObservability,
      handoff: canManageHandoff,
    };
    if (!tabAllowed[tab]) {
      setTab("chat");
    }
  }, [tab, canViewKnowledge, canManageUsers, canViewObservability, canManageHandoff, setTab]);

  if (!me) return null;

  return (
    <div className="app-shell">
      <Sidebar
        sessions={chat.sessions}
        activeSessionId={chat.activeSessionId}
        onSelect={chat.setActiveSessionId}
        onNew={chat.startNewSession}
        onRefresh={() => void chat.loadSessions()}
        onRename={(id) => void chat.rename(id)}
        onDelete={(id) => void chat.remove(id)}
        canSendChat={canSendChat}
      />

      <main className="app-main">
        <Header />

        <div className="app-content">
          {tab === "chat" && <ChatPage chat={chat} canSendChat={canSendChat} />}
          {tab === "knowledge" && canViewKnowledge && <KnowledgePage />}
          {tab === "users" && canManageUsers && <UsersPage />}
          {tab === "agent-runs" && canViewObservability && <AgentRunsPage />}
          {tab === "handoff" && canManageHandoff && <HandoffPage />}
        </div>

        {error ? (
          <div className="toast toast--error" role="alert">
            <span>{error}</span>
            <button type="button" onClick={clearError} aria-label="关闭">
              ×
            </button>
          </div>
        ) : null}
      </main>
    </div>
  );
}
