import { useEffect, useState } from "react";
import { fetchAgentRunDetail, fetchAgentRuns } from "../api/observability";
import { useAuth } from "../contexts/AuthContext";
import { useApp } from "../contexts/AppContext";
import type { AgentRunDetail, AgentRunListItem } from "../types";

export function AgentRunsPage() {
  const { token } = useAuth();
  const { setError } = useApp();
  const [runs, setRuns] = useState<AgentRunListItem[]>([]);
  const [selected, setSelected] = useState<AgentRunDetail | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!token) return;
    void (async () => {
      setLoading(true);
      try {
        const data = await fetchAgentRuns(token, { limit: 50 });
        setRuns(data.runs || []);
      } catch (err) {
        setError((err as Error).message);
      } finally {
        setLoading(false);
      }
    })();
  }, [token, setError]);

  async function openRun(runId: string) {
    if (!token) return;
    try {
      setSelected(await fetchAgentRunDetail(token, runId));
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <div className="agent-runs-page">
      <h2>Agent 运行记录</h2>
      {loading ? <p>加载中…</p> : null}
      <div className="agent-runs-layout">
        <table className="agent-runs-table">
          <thead>
            <tr>
              <th>时间</th>
              <th>意图</th>
              <th>状态</th>
              <th>步数</th>
              <th>耗时</th>
            </tr>
          </thead>
          <tbody>
            {runs.map((run) => (
              <tr key={run.id} onClick={() => void openRun(run.id)} className="agent-runs-table__row">
                <td>{new Date(run.created_at).toLocaleString()}</td>
                <td>{run.intent || "-"}</td>
                <td>{run.status}</td>
                <td>{run.step_count}</td>
                <td>{run.total_latency_ms ?? "-"} ms</td>
              </tr>
            ))}
          </tbody>
        </table>
        {selected ? (
          <aside className="agent-runs-detail">
            <h3>运行详情</h3>
            <p>trace: {selected.trace_id}</p>
            <p>session: {selected.session_id}</p>
            <p>状态: {selected.status}</p>
            {selected.error_message ? <p className="text-error">{selected.error_message}</p> : null}
            <ol>
              {selected.timeline.map((step) => (
                <li key={step.id}>
                  <strong>{step.phase}</strong> — {step.summary || "(无摘要)"}
                  {step.duration_ms != null ? ` (${step.duration_ms}ms)` : ""}
                </li>
              ))}
            </ol>
          </aside>
        ) : (
          <aside className="agent-runs-detail agent-runs-detail--empty">选择一条记录查看详情</aside>
        )}
      </div>
    </div>
  );
}
