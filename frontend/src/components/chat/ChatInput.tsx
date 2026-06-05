import { FormEvent } from "react";
import { Button } from "../ui/Button";

type ChatInputProps = {
  input: string;
  useRag: boolean;
  busy: boolean;
  canSend: boolean;
  showRagToggle?: boolean;
  placeholder?: string;
  submitLabel?: string;
  onInputChange: (value: string) => void;
  onRagChange: (value: boolean) => void;
  onSubmit: () => void;
};

export function ChatInput({
  input,
  useRag,
  busy,
  canSend,
  showRagToggle = true,
  placeholder = "请输入用户问题...",
  submitLabel,
  onInputChange,
  onRagChange,
  onSubmit,
}: ChatInputProps) {
  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    onSubmit();
  }

  return (
    <form className="chat-input" onSubmit={handleSubmit}>
      <div className="chat-input__toolbar">
        {showRagToggle ? (
          <label className="toggle">
            <input type="checkbox" checked={useRag} onChange={(e) => onRagChange(e.target.checked)} />
            <span className="toggle__track" />
            <span>启用 RAG 知识检索</span>
          </label>
        ) : null}
      </div>
      <div className="chat-input__row">
        <textarea
          value={input}
          onChange={(e) => onInputChange(e.target.value)}
          placeholder={placeholder}
          rows={3}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              if (!busy && canSend && input.trim()) onSubmit();
            }
          }}
        />
        <Button type="submit" variant="primary" disabled={busy || !canSend || !input.trim()}>
          {submitLabel ?? (busy ? "发送中..." : canSend ? "发送" : "无权限")}
        </Button>
      </div>
    </form>
  );
}
