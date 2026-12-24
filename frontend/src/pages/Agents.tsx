import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Card, Loading, Table } from "../components/ui";
import { api } from "../services/api";
import { label, num, when } from "../utils/format";

export default function Agents() {
  const [open, setOpen] = useState<string | null>(null);
  const list = useQuery({ queryKey: ["agents"], queryFn: () => api("/agents"), refetchInterval: 5000 });
  const detail = useQuery({ queryKey: ["agent", open], enabled: !!open, queryFn: () => api(`/agents/${open}`) });
  return (
    <>
      <h1>Agent management</h1>
      <Loading query={list} />
      <Card>
        <Table head={["Agent", "Role", "Responsibilities", "Status", "Runs", "Success", "Avg seconds", "Tokens", ""]}
          rows={(list.data ?? []).map((a: any) => [label(a.name), a.role, a.responsibilities.join(", "), <Badge value={a.status} />,
            a.metrics?.executions ?? 0, a.metrics ? `${Math.round(a.metrics.success_rate * 100)}%` : "–",
            a.metrics ? num(a.metrics.avg_latency_ms / 1000) : "–", a.metrics?.tokens ?? 0,
            <button onClick={() => setOpen(a.name)}>Recent runs</button>])} />
      </Card>
      {open && (
        <Card title={`Recent executions: ${label(open)}`}>
          <Table head={["Time", "Workflow", "Model", "Result", "Error"]} rows={(detail.data?.recent ?? []).map((e: any) => [
            when(e.created_at), <Link to={`/workflows/${e.workflow_id}`}>open</Link>, e.model, <Badge value={e.status} />, e.error ?? ""])} />
        </Card>
      )}
    </>
  );
}
