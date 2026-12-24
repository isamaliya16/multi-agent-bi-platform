import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Badge, Card, Problem, Table, useAction } from "../components/ui";
import { api, apiPage } from "../services/api";
import { label, num, when } from "../utils/format";

const AGENTS = ["orchestrator", "data_analyst", "research", "strategy", "reviewer", "report_generator", "security"];
const TESTABLE = ["orchestrator", "data_analyst", "strategy", "security"];

export default function Studio() {
  const [agent, setAgent] = useState("data_analyst");
  return (
    <>
      <h1>Prompt engineering studio</h1>
      <label className="inline">Agent
        <select value={agent} onChange={(e) => setAgent(e.target.value)}>{AGENTS.map((a) => <option key={a} value={a}>{label(a)}</option>)}</select>
      </label>
      <Versions key={agent} agent={agent} />
    </>
  );
}

function Versions({ agent }: { agent: string }) {
  const list = useQuery({ queryKey: ["prompts", agent], queryFn: () => api(`/prompts/${agent}`) });
  const versions: any[] = list.data?.versions ?? [];
  const [chosen, setChosen] = useState<string>();
  const current = versions.find((v) => v.id === chosen) ?? versions.find((v) => v.active);
  const [picked, setPicked] = useState<string[]>([]);
  const activate = useAction((id: string) => api(`/prompts/versions/${id}/activate`, "POST"));
  const diff = useQuery({ queryKey: ["diff", picked], enabled: picked.length === 2, queryFn: () => api(`/prompts/compare/${picked[0]}/${picked[1]}`) });
  const toggle = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id].slice(-4)));
  return (
    <>
      <Problem error={list.error ?? activate.error} />
      <Card title="Version history">
        <Table head={["Compare", "Version", "Description", "Created", "State", ""]} rows={versions.map((v) => [
          <input type="checkbox" aria-label={`Select version ${v.version}`} checked={picked.includes(v.id)} onChange={() => toggle(v.id)} />,
          <button className="link" onClick={() => setChosen(v.id)}>v{v.version}</button>, v.description, when(v.created_at),
          <Badge value={v.active ? "active" : "inactive"} />,
          !v.active && <button onClick={() => confirm(`Use v${v.version} for all new workflows?`) && activate.mutate(v.id)}>Activate</button>])} />
        {picked.length === 2 && diff.data && (
          <>
            <h3>Differences</h3>
            {Object.entries<string[]>(diff.data).map(([section, lines]) => <pre key={section}><b>{section}</b>{"\n" + lines.join("\n")}</pre>)}
          </>
        )}
      </Card>
      {current && <Editor key={current.id} agent={agent} version={current} />}
      {current && TESTABLE.includes(agent) && <Testing agent={agent} version={current} picked={picked} />}
      {!TESTABLE.includes(agent) && <p className="muted">Automated tests exist for: {TESTABLE.map(label).join(", ")}.</p>}
    </>
  );
}

function Editor({ agent, version }: { agent: string; version: any }) {
  const [body, setBody] = useState<Record<string, string>>(version.body);
  const [description, setDescription] = useState("");
  const save = useAction(() => api(`/prompts/${agent}/versions`, "POST", { description, body }), () => setDescription(""));
  return (
    <Card title={`Editor, based on v${version.version}`}>
      {Object.entries(body).map(([k, v]) => (
        <label key={k}>{label(k)}<textarea aria-label={label(k)} rows={Math.min(8, Math.ceil(v.length / 90) + 1)} value={v} onChange={(e) => setBody({ ...body, [k]: e.target.value })} /></label>
      ))}
      <label>What changed<input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Shorter findings" /></label>
      <Problem error={save.error} />
      <button className="primary" disabled={description.trim().length < 3 || save.isPending} onClick={() => save.mutate()}>Save as new version</button>
      {save.isSuccess && <span className="muted"> Saved. It is inactive until you activate it.</span>}
    </Card>
  );
}

function Testing({ agent, version, picked }: { agent: string; version: any; picked: string[] }) {
  const cases = useQuery({ queryKey: ["cases", agent], queryFn: () => api(`/evaluations/cases/${agent}`) });
  const [inputs, setInputs] = useState("");
  const [bad, setBad] = useState("");
  const [runId, setRunId] = useState<string>();
  const [repeats, setRepeats] = useState(1);
  const single = useAction((body: object) => api(`/prompts/versions/${version.id}/test`, "POST", { inputs: body }));
  const start = useAction(() => api("/evaluations", "POST", { agent, version_ids: picked.length ? picked : [version.id], repeats }), (r) => setRunId(r.id));
  const history = useQuery({ queryKey: ["evaluations"], queryFn: () => apiPage("/evaluations?limit=10") });
  const run = useQuery({ queryKey: ["evaluation", runId], enabled: !!runId, queryFn: () => api(`/evaluations/${runId}`),
    refetchInterval: (s) => (s.state.data?.status === "running" || !s.state.data ? 1500 : false) });
  const tryIt = () => {
    try {
      setBad("");
      single.mutate(JSON.parse(inputs));
    } catch {
      setBad("The test case must be a JSON object of text values.");
    }
  };
  return (
    <>
      <Card title="Try one test case">
        <label>Start from a scenario
          <select defaultValue="" onChange={(e) => setInputs(JSON.stringify(cases.data?.find((c: any) => c.id === e.target.value)?.inputs ?? {}, null, 2))}>
            <option value="">Choose…</option>
            {cases.data?.map((c: any) => <option key={c.id}>{c.id}</option>)}
          </select>
        </label>
        <label>Inputs (JSON)<textarea rows={6} value={inputs} onChange={(e) => setInputs(e.target.value)} /></label>
        <button disabled={!inputs || single.isPending} onClick={tryIt}>Run with v{version.version}</button>
        {bad && <p className="problem">{bad}</p>}
        <Problem error={single.error} />
        {single.data && (
          <>
            <p className="muted">{single.data.latency_ms} ms · {single.data.input_tokens + single.data.output_tokens} tokens {single.data.error}</p>
            <pre>{JSON.stringify(single.data.output, null, 2)}</pre>
          </>
        )}
      </Card>
      <Card title="Evaluate on the fixed scenarios">
        <p className="muted">Runs {picked.length ? `the ${picked.length} selected versions` : `v${version.version}`} on {cases.data?.length ?? "…"} scenarios. Results never change the active prompt.</p>
        <div className="row">
          <label className="inline">Repeats <input type="number" min={1} max={5} value={repeats} onChange={(e) => setRepeats(Number(e.target.value))} /></label>
          <button className="primary" disabled={start.isPending} onClick={() => start.mutate()}>Run evaluation</button>
        </div>
        <Problem error={start.error} />
        <Table head={["Started", "Agent", "Status", ""]} empty="No evaluations yet." rows={(history.data?.data ?? []).map((r) => [
          when(r.created_at), label(r.agent), <Badge value={r.status} />, <button onClick={() => setRunId(r.id)}>View</button>])} />
        {run.data && (
          <>
            <h3>Results: {label(run.data.agent)}, model {run.data.summary.model ?? "…"} <Badge value={run.data.status} /></h3>
            <Table head={["Version", "Pass rate", "Quality", "Consistency", "Failure rate", "Avg ms", "Tokens", "Failed cases"]}
              rows={Object.values<any>(run.data.summary.versions ?? {}).map((s) => [`v${s.version}`, `${num(s.pass_rate * 100)}%`, s.quality_score,
                s.consistency, s.failure_rate, s.avg_latency_ms, s.tokens, s.failed_cases.join(", ") || "none"])} />
            <h3>Each scenario</h3>
            <Table head={["Scenario", "Version", "Result", "Failed checks", "Output"]} empty="Results appear as scenarios finish."
              rows={run.data.results.map((r: any) => [r.case_id, `v${run.data.summary.versions?.[r.prompt_version_id]?.version ?? "?"}`,
                <Badge value={r.passed ? "ok" : "failed"} />,
                r.error ?? (Object.entries(r.checks).filter(([, passed]) => !passed).map(([name]) => name).join(", ") || "none"),
                <details><summary>Show</summary><pre>{JSON.stringify(r.output, null, 2)}</pre></details>])} />
          </>
        )}
      </Card>
    </>
  );
}
