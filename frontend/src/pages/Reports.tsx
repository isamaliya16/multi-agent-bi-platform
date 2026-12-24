import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Badge, Card, Loading, Pager, Problem, Table, useAction } from "../components/ui";
import { api, apiPage, download } from "../services/api";
import { when } from "../utils/format";

export default function Reports() {
  const { id } = useParams();
  const [offset, setOffset] = useState(0);
  const list = useQuery({ queryKey: ["reports", offset], queryFn: () => apiPage(`/reports?limit=10&offset=${offset}`) });
  const report = useQuery({ queryKey: ["report", id], enabled: !!id, queryFn: () => api(`/reports/${id}`) });
  const save = useAction((format: string) => download(`/reports/${id}/export?format=${format}`, `report-v${report.data.version}.${format}`));
  return (
    <>
      <h1>Reports</h1>
      <Card title="History">
        <Loading query={list} />
        <Table head={["Title", "Version", "Approval status", "Created"]} rows={(list.data?.data ?? []).map((r) => [
          <Link to={`/reports/${r.id}`}>{r.title}</Link>, r.version, <Badge value={r.status} />, when(r.created_at)])} />
        <Pager meta={list.data?.meta} onPage={setOffset} />
      </Card>
      {id && report.data && (
        <Card title={`Preview: ${report.data.title}`} actions={<>
          <Badge value={report.data.status} />
          {["pdf", "docx", "html"].map((f) => <button key={f} disabled={save.isPending} onClick={() => save.mutate(f)}>Export {f.toUpperCase()}</button>)}
          <Link className="button" to={`/workflows/${report.data.workflow_id}`}>Workflow</Link>
        </>}>
          <Problem error={save.error} />
          {/* an empty sandbox blocks scripts, forms and access to this page */}
          <iframe title="Report preview" sandbox="" srcDoc={report.data.html} />
        </Card>
      )}
      {id && <Loading query={report} />}
    </>
  );
}
