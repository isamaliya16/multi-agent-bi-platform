import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Badge, Card, Loading, Pager, Problem, Table, useAction } from "../components/ui";
import { useAuth } from "../hooks/useAuth";
import { api, apiPage } from "../services/api";
import { ACTIVE, label, num, when } from "../utils/format";

export function WorkflowList() {
  const [offset, setOffset] = useState(0);
  const [status, setStatus] = useState("");
  const q = useQuery({ queryKey: ["workflows", offset, status], refetchInterval: 4000,
    queryFn: () => apiPage(`/workflows?limit=20&offset=${offset}${status && `&status=${status}`}`) });
  return (
    <>
      <h1>Workflow monitor</h1>
      <Card title="History" actions={
        <select aria-label="Filter by status" value={status} onChange={(e) => { setStatus(e.target.value); setOffset(0); }}>
          <option value="">All statuses</option>
          {["queued", "running", "awaiting_approval", "completed", "failed", "rejected", "cancelled", "blocked"].map((s) => <option key={s} value={s}>{label(s)}</option>)}
        </select>}>
        <Loading query={q} />
        <Table head={["Title", "Status", "Type", "Created"]} rows={(q.data?.data ?? []).map((w) => [
          <Link to={`/workflows/${w.id}`}>{w.title}</Link>, <Badge value={w.status} />, w.intent ? label(w.intent) : "–", when(w.created_at)])} />
        <Pager meta={q.data?.meta} onPage={setOffset} />
      </Card>
    </>
  );
}

/** Tasks laid out in dependency order: each column can start when the ones before it finish. */
export function TaskFlow({ tasks }: { tasks: any[] }) {
  const depth = (t: any): number => (t.depends_on.length ? 1 + Math.max(...t.depends_on.map((k: string) => depth(tasks.find((x) => x.task_key === k)))) : 0);
  const columns: any[][] = [];
  tasks.forEach((t) => (columns[depth(t)] ??= []).push(t));
  if (!tasks.length) return <p className="muted">The plan appears once the request has been classified.</p>;
  return (
    <ol className="flow">
      {columns.map((col, i) => (
        <li key={i}>
          {col.map((t) => (
            <div key={t.task_key} className={`task ${t.status}`}>
              <b>{label(t.task_key)}</b>
              <span>{label(t.agent)}</span>
              <Badge value={t.status} />
              {t.attempt > 1 && <span className="muted">attempt {t.attempt}</span>}
              {t.depends_on.length > 0 && <span className="muted">after {t.depends_on.join(", ")}</span>}
            </div>
          ))}
        </li>
      ))}
    </ol>
  );
}

export function WorkflowDetail() {
  const { id } = useParams();
  const { can } = useAuth();
  const [feedback, setFeedback] = useState("");
  const q = useQuery({ queryKey: ["workflow", id], queryFn: () => api(`/workflows/${id}`),
    refetchInterval: (s) => (!s.state.data || ACTIVE.includes(s.state.data.status) ? 1500 : 10000) });
  const act = useAction((a: { path: string; body?: object }) => api(`/workflows/${id}/${a.path}`, "POST", a.body), () => setFeedback(""));
  const w = q.data;
  if (!w) return <Loading query={q} />;
  const active = w.tasks.filter((t: any) => t.status === "running").map((t: any) => label(t.agent));
  const count = (s: string) => w.tasks.filter((t: any) => t.status === s).length;
  const report = w.reports.at(-1);
  return (
    <>
      <h1>{w.title} <Badge value={w.status} /></h1>
      <p>{w.request}</p>
      {w.error && <p role="alert" className="problem">{w.error}</p>}
      <p className="muted">
        Active agent: {active.join(", ") || "none"} · Completed {count("completed")} · Pending {count("pending")} · Failed {count("failed")} ·
        Model calls {w.llm_calls} · Tokens {num(w.input_tokens + w.output_tokens)}
      </p>
      <div className="row">
        {w.status === "draft" && <button onClick={() => act.mutate({ path: "start" })}>Start</button>}
        {["draft", "queued", "running", "awaiting_approval"].includes(w.status) && <button onClick={() => act.mutate({ path: "cancel" })}>Cancel workflow</button>}
        {w.status === "failed" && <button onClick={() => act.mutate({ path: "resume" })}>Resume from last checkpoint</button>}
        {report && <Link className="button" to={`/reports/${report.id}`}>Open report (v{report.version})</Link>}
      </div>
      <Problem error={act.error} />
      {w.status === "awaiting_approval" && (
        <Card title="Approval needed: publish report">
          {can("report:approve") ? (
            <>
              <label>Feedback (required when requesting changes)<textarea value={feedback} onChange={(e) => setFeedback(e.target.value)} rows={2} /></label>
              <div className="row">
                <button className="primary" disabled={act.isPending} onClick={() => act.mutate({ path: "decision", body: { action: "approve", feedback } })}>Approve</button>
                <button disabled={act.isPending || !feedback.trim()} onClick={() => act.mutate({ path: "decision", body: { action: "modify", feedback } })}>Request changes</button>
                <button disabled={act.isPending} onClick={() => act.mutate({ path: "decision", body: { action: "reject", feedback } })}>Reject</button>
              </div>
            </>
          ) : <p>Waiting for a manager or administrator to decide.</p>}
        </Card>
      )}
      <Card title="Tasks and dependencies"><TaskFlow tasks={w.tasks} /></Card>
      <Card title="Execution timeline">
        <Table head={["Time", "Agent", "Attempt", "Result", "Seconds", "Tokens", "Error"]} rows={w.executions.map((e: any) => [
          when(e.created_at), label(e.agent), e.attempt, <Badge value={e.status} />, e.latency_ms / 1000, e.input_tokens + e.output_tokens, e.error ?? ""])} />
      </Card>
      <Card title="Tool use">
        <Table head={["Time", "Agent", "Tool", "Result", "Detail"]} rows={w.tool_calls.map((t: any) => [when(t.created_at), label(t.agent), label(t.tool), <Badge value={t.status} />, t.detail ?? ""])} />
      </Card>
      <Card title="Evidence">
        <Table head={["ID", "What it is", "Value", "Source"]} empty="Evidence is listed once a report has been drafted."
          rows={w.evidence.map((e: any) => [e.key, e.description, e.value?.value ?? "–", e.source])} />
      </Card>
    </>
  );
}
