import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { Pager, Table } from "../components/ui";
import { api, ApiError, token } from "../services/api";
import { num } from "../utils/format";
import { TaskFlow } from "./Monitor";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

test("tasks are laid out by dependency depth", () => {
  const task = (task_key: string, depends_on: string[]) => ({ task_key, depends_on, agent: "x", status: "pending", attempt: 0 });
  const { container } = render(<TaskFlow tasks={[task("analysis", []), task("research", []), task("strategy", ["analysis", "research"]), task("review", ["strategy"])]} />);
  expect([...container.querySelectorAll(".flow > li")].map((li) => li.querySelectorAll(".task").length)).toEqual([2, 1, 1]);
});

test("empty table and short pager", () => {
  render(<><Table head={["a"]} rows={[]} empty="None here" /><Pager meta={{ total: 2, limit: 10, offset: 0 }} onPage={() => {}} /></>);
  expect(screen.getByText("None here")).toBeTruthy();
  expect(screen.queryByText("Next")).toBeNull();
});

test("api sends the token and reports server messages", async () => {
  token.set("abc");
  const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ error: { message: "Nope" } }), { status: 403 }));
  vi.stubGlobal("fetch", fetch);
  await expect(api("/x")).rejects.toEqual(new ApiError(403, "Nope"));
  expect(fetch.mock.calls[0][1].headers.get("Authorization")).toBe("Bearer abc");
  token.set(null);
  expect(num(null)).toBe("–");
});
