import type { LocalMessage } from "../../types";
import { BotIcon, UserIcon } from "../ui/Icons";
import { AgentStepsPanel } from "./AgentStepsPanel";

const roleLabels: Record<string, string> = {
  user: "用户",
  assistant: "客服智能体",
  human_agent: "人工客服",
  system: "系统",
};

type MessageBubbleProps = {
  message: LocalMessage;
  canFeedback?: boolean;
  onFeedback?: (messageId: string, rating: "up" | "down") => void;
};

export function MessageBubble({ message, canFeedback, onFeedback }: MessageBubbleProps) {
  const isUser = message.role === "user";
  const isAssistant = message.role === "assistant";
  const isRateable = isAssistant || message.role === "human_agent";
  const roleClass =
    message.role === "human_agent"
      ? "message message--human"
      : message.role === "system"
        ? "message message--system"
        : isUser
          ? "message message--user"
          : "message message--assistant";

  return (
    <article className={roleClass}>
      <div className="message__avatar">{isUser ? <UserIcon /> : <BotIcon />}</div>
      <div className="message__body">
        <div className="message__meta">{roleLabels[message.role] || message.role}</div>
        <div className="message__content">{message.content || (isUser ? "" : "思考中...")}</div>
        {message.citations && message.citations.length > 0 ? (
          <details className="message__citations">
            <summary>引用知识片段（{message.citations.length}）</summary>
            <ul>
              {message.citations.map((item) => (
                <li key={item.chunk_id}>
                  <span className="citation-score">[{item.score.toFixed(2)}]</span>
                  {item.content}
                </li>
              ))}
            </ul>
          </details>
        ) : null}
        {isAssistant ? (
          <AgentStepsPanel
            steps={message.steps || []}
            runStatus={message.runStatus}
            traceSummary={message.agent_trace_summary}
          />
        ) : null}
        {canFeedback && isRateable && message.content && onFeedback ? (
          <div className="message__feedback">
            <button
              type="button"
              className={message.feedback === "up" ? "feedback-btn feedback-btn--active" : "feedback-btn"}
              onClick={() => onFeedback(message.id, "up")}
              title="有帮助"
            >
              👍
            </button>
            <button
              type="button"
              className={message.feedback === "down" ? "feedback-btn feedback-btn--active" : "feedback-btn"}
              onClick={() => onFeedback(message.id, "down")}
              title="无帮助"
            >
              👎
            </button>
          </div>
        ) : null}
      </div>
    </article>
  );
}
