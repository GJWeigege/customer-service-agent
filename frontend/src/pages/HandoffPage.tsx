import { useCallback, useEffect, useState } from "react";
import {
  claimHandoff,
  fetchHandoffQueue,
  fetchSessionMessages,
  humanReply,
  releaseHandoff,
} from "../api";
import { SessionStatusBadge } from "../components/chat/SessionStatusBadge";
import { Button } from "../components/ui/Button";
import { useAuth } from "../contexts/AuthContext";
import { useApp } from "../contexts/AppContext";
import type { LocalMessage, SessionSummary } from "../types";

export function HandoffPage() {
  const { token, me } = useAuth();
  const { setError } = useApp();
  const [queue, setQueue] = useState<SessionSummary[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [messages, setMessages] = useState<LocalMessage[]>([]);
  const [reply, setReply] = useState("");
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);

  const selected = queue.find((s) => s.id === selectedId) || null;

  const loadQueue = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    try {
      setQueue(await fetchHandoffQueue(token));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }, [token, setError]);

  const loadMessages = useCallback(
    async (sessionId: string) => {
      if (!token) return;
      const data = await fetchSessionMessages(token, sessionId);
      setMessages(
        data.messages.map((m) => ({
          ...m,
          steps: [],
        }))
      );
    },
    [token]
  );

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  useEffect(() => {
    if (!selectedId) {
      setMessages([]);
      return;
    }
    void loadMessages(selectedId).catch((err) => setError((err as Error).message));
  }, [selectedId, loadMessages, setError]);

  async function handleClaim(sessionId: string) {
    if (!token) return;
    setBusy(true);
    try {
      const updated = await claimHandoff(token, sessionId);
      setSelectedId(sessionId);
      await loadQueue();
      await loadMessages(sessionId);
      setQueue((prev) =>
        prev.map((s) => (s.id === sessionId ? { ...s, ...updated } : s))
      );
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function handleRelease() {
    if (!token || !selectedId) return;
    setBusy(true);
    try {
      await releaseHandoff(token, selectedId);
      setSelectedId("");
      setReply("");
      await loadQueue();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function handleReply() {
    if (!token || !selectedId || !reply.trim()) return;
    setBusy(true);
    try {
      await humanReply(token, selectedId, reply.trim());
      setReply("");
      await loadMessages(selectedId);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const canReply =
    selected?.status === "human_active" && selected.assigned_agent_id === me?.id;

  return (
    <div className="handoff-page">
      <div className="handoff-page__header">
        <h2>人工接待队列</h2>
        <Button variant="ghost" onClick={() => void loadQueue()} disabled={loading}>
          刷新
        </Button>
      </div>

      <div className="handoff-layout">
        <table className="handoff-table">
          <thead>
            <tr>
              <th>会话</th>
              <th>用户</th>
              <th>状态</th>
              <th>等待时间</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {queue.length === 0 ? (
              <tr>
                <td colSpan={5} className="handoff-table__empty">
                  {loading ? "加载中…" : "暂无待接入会话"}
                </td>
              </tr>
            ) : (
              queue.map((s) => (
                <tr
                  key={s.id}
                  className={selectedId === s.id ? "handoff-table__row handoff-table__row--active" : "handoff-table__row"}
                  onClick={() => setSelectedId(s.id)}
                >
                  <td>{s.title || "未命名会话"}</td>
                  <td>{s.user_id || "-"}</td>
                  <td>
                    <SessionStatusBadge status={s.status || "waiting_human"} />
                  </td>
                  <td>{new Date(s.updated_at).toLocaleString()}</td>
                  <td>
                    {s.status === "waiting_human" ? (
                      <Button
                        variant="primary"
                        disabled={busy}
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleClaim(s.id);
                        }}
                      >
                        接入
                      </Button>
                    ) : s.assigned_agent_id === me?.id ? (
                      <span className="handoff-table__mine">接待中</span>
                    ) : (
                      <span className="handoff-table__other">他人接待</span>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>

        <aside className="handoff-detail">
          {!selected ? (
            <p className="handoff-detail__empty">选择一条会话查看详情并回复</p>
          ) : (
            <>
              <div className="handoff-detail__head">
                <h3>{selected.title || "未命名会话"}</h3>
                <SessionStatusBadge status={selected.status || "waiting_human"} />
              </div>
              <div className="handoff-detail__messages">
                {messages.map((m) => (
                  <div key={m.id} className={`handoff-msg handoff-msg--${m.role}`}>
                    <span className="handoff-msg__role">{m.role}</span>
                    <p>{m.content}</p>
                  </div>
                ))}
              </div>
              {canReply ? (
                <div className="handoff-detail__reply">
                  <textarea
                    value={reply}
                    onChange={(e) => setReply(e.target.value)}
                    placeholder="输入人工回复…"
                    rows={3}
                  />
                  <div className="handoff-detail__actions">
                    <Button variant="primary" disabled={busy || !reply.trim()} onClick={() => void handleReply()}>
                      发送回复
                    </Button>
                    <Button variant="ghost" disabled={busy} onClick={() => void handleRelease()}>
                      结束接待
                    </Button>
                  </div>
                </div>
              ) : selected.status === "waiting_human" ? (
                <Button variant="primary" disabled={busy} onClick={() => void handleClaim(selected.id)}>
                  接入此会话
                </Button>
              ) : null}
            </>
          )}
        </aside>
      </div>
    </div>
  );
}
