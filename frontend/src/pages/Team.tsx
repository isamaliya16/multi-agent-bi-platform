import { useQuery } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { Badge, Card, Problem, Table, useAction } from "../components/ui";
import { api, apiPage } from "../services/api";

export default function Team() {
  const users = useQuery({ queryKey: ["users"], queryFn: () => apiPage("/users?limit=100") });
  const add = useAction(async (form: HTMLFormElement) => {
    const body = Object.fromEntries(new FormData(form));
    await api("/users", "POST", { ...body, department: body.department || null });
    form.reset();
  });
  return (
    <>
      <h1>Team</h1>
      <Card title="Add a user">
        <form className="grid" onSubmit={(e: FormEvent<HTMLFormElement>) => { e.preventDefault(); add.mutate(e.currentTarget); }}>
          <label>Email<input name="email" type="email" required /></label>
          <label>Temporary password<input name="password" type="password" required minLength={10} autoComplete="new-password" /></label>
          <label>Role<select name="role"><option>employee</option><option>manager</option><option>admin</option></select></label>
          <label>Department<input name="department" /></label>
          <button className="primary">Add user</button>
        </form>
        <Problem error={add.error} />
      </Card>
      <Card title="Users">
        <Table head={["Email", "Role", "State"]} rows={(users.data?.data ?? []).map((u) => [u.email, u.roles.join(", "), <Badge value={u.active ? "active" : "inactive"} />])} />
      </Card>
    </>
  );
}
