import { useAuth, usePermissions } from "../../contexts/AuthContext";
import { useApp } from "../../contexts/AppContext";
import { Badge, roleVariant } from "../ui/Badge";
import { ActivityIcon, BookIcon, BotIcon, ChatIcon, ShieldIcon, UserIcon } from "../ui/Icons";
import type { AppTab } from "../../types";

const tabs: { id: AppTab; label: string; icon: React.ReactNode; permission?: boolean }[] = [
  { id: "chat", label: "聊天", icon: <ChatIcon /> },
  { id: "knowledge", label: "知识库", icon: <BookIcon /> },
  { id: "handoff", label: "人工接待", icon: <UserIcon /> },
  { id: "users", label: "权限管理", icon: <ShieldIcon /> },
  { id: "agent-runs", label: "Agent 运行", icon: <ActivityIcon /> },
];

export function Header() {
  const { me } = useAuth();
  const { canManageUsers, canViewKnowledge, canViewObservability, canManageHandoff } =
    usePermissions();
  const { tab, setTab } = useApp();

  if (!me) return null;

  return (
    <header className="app-header">
      <div className="app-header__brand">
        <div className="app-header__logo">
          <BotIcon />
        </div>
        <div>
          <h1>客服聊天智能体</h1>
          <p>智能问答 · 知识检索 · 权限管控</p>
        </div>
      </div>

      <div className="app-header__user">
        <span className="app-header__username">{me.username}</span>
        <Badge variant={roleVariant(me.role)}>{me.role}</Badge>
      </div>

      <nav className="app-nav">
        {tabs.map((item) => {
          if (item.id === "users" && !canManageUsers) return null;
          if (item.id === "knowledge" && !canViewKnowledge) return null;
          if (item.id === "agent-runs" && !canViewObservability) return null;
          if (item.id === "handoff" && !canManageHandoff) return null;
          return (
            <button
              key={item.id}
              className={tab === item.id ? "app-nav__item app-nav__item--active" : "app-nav__item"}
              onClick={() => setTab(item.id)}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>
    </header>
  );
}
