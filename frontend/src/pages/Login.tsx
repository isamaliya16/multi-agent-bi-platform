import { useState, type FormEvent } from "react";
import { Problem } from "../components/ui";
import { useAuth } from "../hooks/useAuth";

export default function Login() {
  const { signIn } = useAuth();
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setError(null);
    const form = Object.fromEntries(new FormData(e.currentTarget));
    await signIn(creating ? "/auth/register" : "/auth/login", form).catch(setError);
  };
  return (
    <div className="login">
      <form className="card" onSubmit={submit}>
        <h1>{creating ? "Create your organisation" : "Sign in"}</h1>
        {creating && <label>Organisation<input name="organization" required minLength={2} /></label>}
        <label>Email<input name="email" type="email" required autoComplete="username" /></label>
        <label>Password<input name="password" type="password" required minLength={creating ? 10 : 1} autoComplete={creating ? "new-password" : "current-password"} /></label>
        <Problem error={error} />
        <button className="primary">{creating ? "Create account" : "Sign in"}</button>
        <button type="button" className="link" onClick={() => setCreating(!creating)}>
          {creating ? "I already have an account" : "Create a new organisation"}
        </button>
      </form>
    </div>
  );
}
