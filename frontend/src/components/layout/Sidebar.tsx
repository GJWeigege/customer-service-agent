import { useAuth, usePermissions } from "../../contexts/AuthContext";
import { Button } from "../ui/Button";
import { ChatIcon } from "../ui/Icons";

import { SessionStatusBadge } from "../chat/SessionStatusBadge";
import type { SessionSummary } from "../../types";

type SidebarProps = {
  sessions: SessionSummary[];
  activeSessionId: string;
  onSelect: (id: string) => void;
  onNew: () => void;
  onRefresh: () => void;
  onRename: (id: string) => void;
  onDelete: (id: string) => void;
  canSendChat: boolean;
};

export function Sidebar({
  sessions,
  activeSessionId,
  onSelect,
  onNew,
  onRefresh,
  onRename,
  onDelete,
  canSendChat,
}: SidebarProps) {
  const { logout } = useAuth();
  const { canManageOwnSession, canManageAllSession } = usePermissions();
  const canManage = canManageOwnSession || canManageAllSession;

  return (
    <aside className="sidebar">
      <div className="sidebar__header">
        <div className="sidebar__title">
          <ChatIcon />
          <h2>会话列表</h2>
        </div>
        <div className="sidebar__actions">
          <Button variant="ghost" onClick={onRefresh}>
            刷新
          </Button>
          <Button variant="ghost" onClick={logout}>
            退出
          </Button>
        </div>
      </div>

      {canSendChat ? (
        <Button variant="primary" className="sidebar__new-btn" onClick={onNew}>
          + 新会话
        </Button>
      ) : null}

      <ul className="session-list">
        {sessions.length === 0 ? (
          <li className="session-list__empty">暂无会话，点击上方创建</li>
        ) : (
          sessions.map((s) => (
            <li key={s.id} className="session-item">
              <button
                className={activeSessionId === s.id ? "session-card session-card--active" : "session-card"}
                onClick={() => onSelect(s.id)}
              >
                <span className="session-card__title">{s.title || "未命名会话"}</span>
                <span className="session-card__meta">
                  {s.status && s.status !== "bot" ? (
                    <SessionStatusBadge status={s.status} />
                  ) : null}
                  <span className="session-card__time">{new Date(s.updated_at).toLocaleString()}</span>
                </span>
              </button>
              {canManage ? (
                <div className="session-item__actions">
                  <button type="button" onClick={() => onRename(s.id)} title="重命名">
                    ✎
                  </button>
                  <button type="button" onClick={() => onDelete(s.id)} title="删除">
                    ×
                  </button>
                </div>
              ) : null}
            </li>
          ))
        )}
      </ul>
    </aside>
  );
}
