import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Badge, Card, Loading, Pager, Stat, Table } from "../components/ui";
import { useAuth } from "../hooks/useAuth";
import { api, apiPage } from "../services/api";
import { label, when } from "../utils/format";

type View = "executions" | "errors" | "tool-calls" | "logs";

export default function Audit() {
  const { can } = useAuth();
  const [view, setView] = useState<View>("executions");
  const [offset, setOffset] = useState(0);
  const stats = useQuery({ queryKey: ["stats"], queryFn: () => api("/stats/overview") });
  const path = view === "errors" ? "executions?status=failed&" : `${view}?`;
  const q = useQuery({ queryKey: ["audit", view, offset], queryFn: () => apiPage(`/audit/${path}limit=25&offset=${offset}`) });
  const rows = q.data?.data ?? [];
  const tabs: [View, string][] = [["executions", "Agent executions"], ["errors", "Errors"], ["tool-calls", "Tool usage"]];
  if (can("user:manage")) tabs.push(["logs", "Workflow and security events"]);
  return (
    <>
      <h1>Audit and monitoring</h1>
      {stats.data && <div className="stats"><Stat name="Tokens used" value={stats.data.tokens} /><Stat name="Estimated cost" value={stats.data.estimated_cost} /></div>}
      <div className="row tabs">
        {tabs.map(([v, text]) => <button key={v} className={v === view ? "primary" : ""} onClick={() => { setView(v); setOffset(0); }}>{text}</button>)}
      </div>
      <Card>
        <Loading query={q} />
        {(view === "executions" || view === "errors") && (
          <Table head={["Time", "Agent", "Model", "Attempt", "Result", "ms", "Tokens", "Cost", "Error"]} rows={rows.map((e) => [
            when(e.created_at), label(e.agent), e.model, e.attempt, <Badge value={e.status} />, e.latency_ms, e.input_tokens + e.output_tokens, e.cost, e.error ?? ""])} />
        )}
        {view === "tool-calls" && <Table head={["Time", "Agent", "Tool", "Result", "Detail"]} rows={rows.map((t) => [when(t.created_at), label(t.agent), t.tool, <Badge value={t.status} />, t.detail ?? ""])} />}
        {view === "logs" && <Table head={["Time", "Event", "Target", "Detail"]} rows={rows.map((l) => [when(l.created_at), l.action, l.target, JSON.stringify(l.detail)])} />}
        <Pager meta={q.data?.meta} onPage={setOffset} />
      </Card>
    </>
  );
}
