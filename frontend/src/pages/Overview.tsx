import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Badge, Card, Loading, Stat, Table } from "../components/ui";
import { api, apiPage } from "../services/api";
import { when } from "../utils/format";

export default function Overview() {
  const stats = useQuery({ queryKey: ["stats"], queryFn: () => api("/stats/overview"), refetchInterval: 5000 });
  const recent = useQuery({ queryKey: ["recent"], queryFn: () => apiPage("/workflows?limit=8"), refetchInterval: 5000 });
  const s = stats.data;
  return (
    <>
      <h1>Overview</h1>
      <Loading query={stats} />
      {s && (
        <div className="stats">
          <Stat name="Total workflows" value={s.total} />
          <Stat name="Completed" value={s.completed} />
          <Stat name="Failed" value={s.failed} />
          <Stat name="Running" value={s.running} />
          <Stat name="Awaiting approval" value={s.awaiting_approval} />
          <Stat name="Agent executions" value={s.agent_executions} />
          <Stat name="Average time (s)" value={s.avg_execution_seconds} />
          <Stat name="Tokens used" value={s.tokens} />
          <Stat name="Success rate" value={s.success_rate == null ? null : `${Math.round(s.success_rate * 100)}%`} />
        </div>
      )}
      <Card title="Recent workflows">
        <Table head={["Title", "Status", "Created"]} empty="No workflows yet. Create one to get started."
          rows={(recent.data?.data ?? []).map((w) => [<Link to={`/workflows/${w.id}`}>{w.title}</Link>, <Badge value={w.status} />, when(w.created_at)])} />
      </Card>
    </>
  );
}
