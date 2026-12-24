import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Card, Problem, Table, useAction } from "../components/ui";
import { api, apiPage } from "../services/api";
import { num } from "../utils/format";

export default function Create() {
  const go = useNavigate();
  const [selected, setSelected] = useState<string[]>([]);
  const [inspecting, setInspecting] = useState<string | null>(null);
  const files = useQuery({ queryKey: ["files"], queryFn: () => apiPage("/files?limit=50") });
  const inspection = useQuery({ queryKey: ["inspect", inspecting], enabled: !!inspecting, queryFn: () => api(`/files/${inspecting}/inspect`) });
  const upload = useAction(async (list: File[]) => {
    for (const file of list) {
      const body = new FormData();
      body.append("file", file);
      const doc = await api("/files", "POST", body);
      setSelected((s) => [...s, doc.id]);
    }
  });
  const remove = useAction(async (id: string) => {
    setInspecting(null); // close the preview first, so it is not refetched for a deleted file
    await api(`/files/${id}`, "DELETE");
    setSelected((s) => s.filter((x) => x !== id));
  });
  const create = useAction((body: object) => api("/workflows", "POST", body), (w) => go(`/workflows/${w.id}`));

  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const text = (k: string) => (f.get(k) as string).trim() || null;
    const draft = (e.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "draft";
    create.mutate({
      start: !draft,
      title: text("title"), request: text("request"), file_ids: selected,
      settings: { period: text("period"), date_column: text("date_column"), value_column: text("value_column"),
        allow_research: f.has("allow_research"), publish: f.has("publish") },
    });
  };
  const d = inspection.data;
  return (
    <>
      <h1>Create workflow</h1>
      <form onSubmit={submit}>
        <Card title="Your request">
          <label>Title<input name="title" required minLength={3} maxLength={200} placeholder="Q3 sales review" /></label>
          <label>What do you want to know or produce?
            <textarea name="request" required minLength={10} maxLength={4000} rows={4}
              placeholder="Analyse this quarter's sales against the previous quarter, explain any decline and recommend actions." />
          </label>
        </Card>
        <Card title="Files">
          <label>Upload CSV, Excel, PDF, Word or text
            <input type="file" multiple accept=".csv,.xlsx,.pdf,.docx,.txt" onChange={(e) => {
              const picked = Array.from(e.target.files ?? []);
              e.target.value = ""; // so the same file can be chosen again
              if (picked.length) upload.mutate(picked);
            }} />
          </label>
          <Problem error={upload.error ?? remove.error} />
          <Table head={["Use", "File", "Size (KB)", "", ""]} empty="No files uploaded yet."
            rows={(files.data?.data ?? []).map((doc) => [
              <input type="checkbox" aria-label={`Use ${doc.filename}`} checked={selected.includes(doc.id)}
                onChange={(e) => setSelected(e.target.checked ? [...selected, doc.id] : selected.filter((x) => x !== doc.id))} />,
              <>{doc.filename}{doc.flags.length > 0 && <span className="badge failed">suspicious text</span>}</>,
              Math.ceil(doc.size / 1024),
              <button type="button" onClick={() => setInspecting(doc.id)}>Inspect</button>,
              <button type="button" onClick={() => confirm(`Delete ${doc.filename}?`) && remove.mutate(doc.id)}>Delete</button>,
            ])} />
          <Problem error={inspection.error} />
          {d?.profile && (
            <>
              <h3>{num(d.profile.rows)} rows, {num(d.profile.duplicate_rows)} duplicate rows</h3>
              <Table head={["Column", "Type", "Missing", "Unique"]} rows={d.profile.columns.map((c: any) => [c.name, c.type, c.missing, c.unique])} />
              <h3>First rows</h3>
              <Table head={d.preview.columns} rows={d.preview.rows} />
            </>
          )}
          {d?.chunks?.map((c: any) => <p key={c.location}><b>{c.location}</b> {c.text.slice(0, 500)}</p>)}
        </Card>
        <Card title="Options">
          <div className="grid">
            <label>Comparison period
              <select name="period" defaultValue=""><option value="">Decide from request</option><option value="quarter">Quarter</option><option value="month">Month</option></select>
            </label>
            <label>Date column (optional)<input name="date_column" /></label>
            <label>Value column (optional)<input name="value_column" /></label>
          </div>
          <label className="check"><input type="checkbox" name="allow_research" defaultChecked /> Allow web research if configured</label>
          <label className="check"><input type="checkbox" name="publish" defaultChecked /> Publish the report after approval</label>
          <Problem error={create.error} />
          <div className="row">
            <button className="primary" disabled={create.isPending || upload.isPending}>Submit</button>
            <button value="draft" disabled={create.isPending || upload.isPending}>Save as draft</button>
          </div>
        </Card>
      </form>
    </>
  );
}
