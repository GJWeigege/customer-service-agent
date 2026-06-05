import { usePermissions } from "../contexts/AuthContext";
import { ChatInput } from "../components/chat/ChatInput";
import { ChatWindow } from "../components/chat/ChatWindow";
import { SessionStatusBadge } from "../components/chat/SessionStatusBadge";
import { Button } from "../components/ui/Button";
import type { useSessions } from "../hooks/useSessions";

type ChatPageProps = {
  chat: ReturnType<typeof useSessions>;
  canSendChat: boolean;
};

export function ChatPage({ chat, canSendChat }: ChatPageProps) {
  const { canWriteFeedback } = usePermissions();
  const canHandoff =
    Boolean(chat.activeSessionId) &&
    !chat.isDraftSession &&
    chat.sessionStatus === "bot" &&
    canSendChat;

  const inputPlaceholder = chat.isHumanReplyMode
    ? "以人工客服身份回复用户…"
    : chat.sessionStatus === "waiting_human"
      ? "正在排队等待人工客服，您仍可留言…"
      : "请输入用户问题...";

  const submitLabel = chat.isHumanReplyMode
    ? chat.busy
      ? "发送中..."
      : "人工回复"
    : chat.busy
      ? "发送中..."
      : canSendChat
        ? "发送"
        : "无权限";

  return (
    <div className="chat-page">
      {chat.activeSessionId && !chat.isDraftSession ? (
        <div className="chat-page__toolbar">
          <SessionStatusBadge status={chat.sessionStatus} />
          {canHandoff ? (
            <Button
              variant="ghost"
              disabled={chat.busy}
              onClick={() => {
                const reason = prompt("转人工原因（可选）") ?? undefined;
                void chat.handoff(reason || undefined);
              }}
            >
              转人工
            </Button>
          ) : null}
          {chat.sessionStatus === "waiting_human" ? (
            <span className="chat-page__hint">已加入人工队列，请稍候</span>
          ) : null}
          {chat.isHumanReplyMode ? (
            <span className="chat-page__hint">您正在接待此会话</span>
          ) : null}
        </div>
      ) : null}

      <ChatWindow
        messages={chat.messages}
        busy={chat.busy}
        canFeedback={canWriteFeedback}
        onFeedback={(id, rating) => void chat.rateMessage(id, rating)}
      />
      <ChatInput
        input={chat.input}
        useRag={chat.useRag}
        busy={chat.busy}
        canSend={canSendChat || chat.isHumanReplyMode}
        showRagToggle={!chat.isHumanReplyMode}
        placeholder={inputPlaceholder}
        submitLabel={submitLabel}
        onInputChange={chat.setInput}
        onRagChange={chat.setUseRag}
        onSubmit={() => void chat.sendMessage()}
      />
    </div>
  );
}
