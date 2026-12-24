import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, Loading, Stat, Table } from "../components/ui";
import { api, apiPage } from "../services/api";
import { num } from "../utils/format";

const KPIS = ["revenue.total", "revenue.current", "revenue.previous", "revenue.change_pct", "customers.current", "order_value.current"];

export default function Analytics() {
  const [reportId, setReportId] = useState("");
  const reports = useQuery({ queryKey: ["reports", "choices"], queryFn: () => apiPage("/reports?limit=50") });
  const q = useQuery({ queryKey: ["analytics", reportId], queryFn: () => api(`/analytics${reportId && `?report_id=${reportId}`}`) });
  const a = q.data;
  const picker = (
    <label className="inline">Report
      <select value={reportId || a?.report_id || ""} onChange={(e) => setReportId(e.target.value)}>
        <option value="">Newest with data</option>
        {(reports.data?.data ?? []).filter((r) => !["rejected", "superseded", "cancelled"].includes(r.status))
          .map((r) => <option key={r.id} value={r.id}>{r.title} (v{r.version})</option>)}
      </select>
    </label>
  );
  if (!a)
    return (
      <>
        <h1>Business analytics</h1>
        {picker}
        <Loading query={q} />
        {q.data === null && <p>{reportId ? "That report has no figures. Choose another." : "No analysis yet. Run a workflow with a sales file."}</p>}
      </>
    );
  const changes = a.tables.filter((t: any) => t.title.startsWith("Change by"));
  return (
    <>
      <h1>Business analytics</h1>
      {picker}
      <p className="muted">From <Link to={`/reports/${a.report_id}`}>{a.title}</Link></p>
      <div className="stats">
        {a.metrics.filter((m: any) => KPIS.includes(m.id.slice(2))).map((m: any) => <Stat key={m.id} name={m.label} value={m.unit ? `${num(m.value)}${m.unit}` : m.value} />)}
      </div>
      {a.series.length > 0 && (
        <Card title="Monthly trend">
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={a.series} margin={{ left: 20, right: 10 }}>
              <CartesianGrid stroke="#e6e9ee" vertical={false} />
              <XAxis dataKey="period" />
              <YAxis tickFormatter={(v) => num(v)} width={80} />
              <Tooltip formatter={(v) => num(v)} />
              <Line dataKey="value" stroke="#2f6fb0" strokeWidth={2} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </Card>
      )}
      {changes.map((t: any) => (
        <Card key={t.title} title={t.title}>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={t.rows.map((r: any[]) => ({ name: r[0], change: r[3] }))} margin={{ left: 20 }}>
              <CartesianGrid stroke="#e6e9ee" vertical={false} />
              <XAxis dataKey="name" />
              <YAxis tickFormatter={(v) => num(v)} width={80} />
              <Tooltip formatter={(v) => num(v)} />
              <Bar dataKey="change" fill="#2f6fb0" isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
          <Table head={t.columns} rows={t.rows} />
        </Card>
      ))}
      <Card title="Strategy recommendations">
        <Table head={["Priority", "Action", "Problem", "Difficulty", "Risks"]} rows={a.recommendations.map((r: any) => [r.priority, r.solution, r.problem, r.difficulty, r.risks])} />
      </Card>
      {a.limitations.length > 0 && <Card title="Limitations"><ul>{a.limitations.map((l: string) => <li key={l}>{l}</li>)}</ul></Card>}
    </>
  );
}
