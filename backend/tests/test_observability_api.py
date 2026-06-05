from unittest.mock import AsyncMock, MagicMock

import pytest

from app.api.observability import agent_metrics_summary


def _stats_row(*, total: int, completed: int = 0, degraded: int = 0, avg_steps: float = 0.0) -> MagicMock:
    row = MagicMock()
    row.total = total
    row.completed = completed
    row.degraded = degraded
    row.avg_steps = avg_steps
    return row


@pytest.mark.asyncio
async def test_agent_metrics_summary_returns_zeros_when_no_runs():
    db = MagicMock()
    execute_result = MagicMock()
    execute_result.one.return_value = _stats_row(total=0)
    db.execute = AsyncMock(return_value=execute_result)

    result = await agent_metrics_summary(days=7, db=db, _=MagicMock())

    assert result == {
        "total_runs": 0,
        "success_rate": 0,
        "degraded_rate": 0,
        "avg_step_count": 0,
        "p95_latency_ms": 0,
    }
    db.scalar.assert_not_called()


@pytest.mark.asyncio
async def test_agent_metrics_summary_aggregates_stats():
    db = MagicMock()
    execute_result = MagicMock()
    execute_result.one.return_value = _stats_row(total=10, completed=8, degraded=1, avg_steps=3.5)
    db.execute = AsyncMock(return_value=execute_result)
    db.scalar = AsyncMock(return_value=1500)

    result = await agent_metrics_summary(days=7, db=db, _=MagicMock())

    assert result["total_runs"] == 10
    assert result["success_rate"] == 0.8
    assert result["degraded_rate"] == 0.1
    assert result["avg_step_count"] == 3.5
    assert result["p95_latency_ms"] == 1500
    db.scalar.assert_awaited_once()


@pytest.mark.asyncio
async def test_agent_metrics_summary_p95_defaults_to_zero_when_all_latencies_missing():
    db = MagicMock()
    execute_result = MagicMock()
    execute_result.one.return_value = _stats_row(total=3, completed=3, degraded=0, avg_steps=2.0)
    db.execute = AsyncMock(return_value=execute_result)
    db.scalar = AsyncMock(return_value=None)

    result = await agent_metrics_summary(days=7, db=db, _=MagicMock())

    assert result["total_runs"] == 3
    assert result["p95_latency_ms"] == 0
