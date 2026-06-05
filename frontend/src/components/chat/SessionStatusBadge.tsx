import { Badge } from "../ui/Badge";
import type { SessionStatus } from "../../types";

const labels: Record<SessionStatus, string> = {
  bot: "智能助手",
  waiting_human: "等待人工",
  human_active: "人工接待中",
};

const variants: Record<SessionStatus, "default" | "warning" | "success"> = {
  bot: "default",
  waiting_human: "warning",
  human_active: "success",
};

export function SessionStatusBadge({ status }: { status: SessionStatus }) {
  return <Badge variant={variants[status]}>{labels[status]}</Badge>;
}
