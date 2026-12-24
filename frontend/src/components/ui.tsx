import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { label, num } from "../utils/format";

export const Card = ({ title, actions, children }: { title?: string; actions?: ReactNode; children: ReactNode }) => (
  <section className="card">
    {(title || actions) && (
      <header>
        <h2>{title}</h2>
        <div className="row">{actions}</div>
      </header>
    )}
    {children}
  </section>
);

export const Badge = ({ value }: { value: string }) => <span className={`badge ${value}`}>{label(value)}</span>;

export const Stat = ({ name, value }: { name: string; value: unknown }) => (
  <div className="stat">
    <span>{name}</span>
    <strong>{num(value)}</strong>
  </div>
);

export function Table({ head, rows, empty = "Nothing to show yet." }: { head: string[]; rows: ReactNode[][]; empty?: string }) {
  if (!rows.length) return <p className="muted">{empty}</p>;
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>{head.map((h, i) => <th key={i}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>{r.map((c, j) => <td key={j}>{typeof c === "number" ? num(c) : c}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export const Problem = ({ error }: { error: unknown }) =>
  error ? <p role="alert" className="problem">{(error as Error).message}</p> : null;

export function Loading({ query }: { query: { isPending: boolean; error: unknown } }) {
  if (query.error) return <Problem error={query.error} />;
  return query.isPending ? <p className="muted">Loading…</p> : null;
}

export function Pager({ meta, onPage }: { meta?: { total: number; limit: number; offset: number }; onPage: (offset: number) => void }) {
  if (!meta || meta.total <= meta.limit) return null;
  return (
    <div className="row pager">
      <button disabled={meta.offset === 0} onClick={() => onPage(meta.offset - meta.limit)}>Previous</button>
      <span className="muted">{meta.offset + 1}–{Math.min(meta.offset + meta.limit, meta.total)} of {meta.total}</span>
      <button disabled={meta.offset + meta.limit >= meta.total} onClick={() => onPage(meta.offset + meta.limit)}>Next</button>
    </div>
  );
}

/** A mutation that refreshes every query when it succeeds. */
export function useAction<T = void, R = any>(fn: (arg: T) => Promise<R>, then?: (result: R) => void) {
  const cache = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (r) => {
      cache.invalidateQueries();
      then?.(r);
    },
  });
}
