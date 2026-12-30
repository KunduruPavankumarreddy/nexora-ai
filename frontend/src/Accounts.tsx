import { useEffect, useState } from "react";
import { api } from "./api";
type Account = { id: number; login: string; name: string; roles: string[] };
export function Accounts() {
  const [people, set] = useState<Account[]>([]),
    [error, fail] = useState(""),
    [busy, wait] = useState(true);
  async function load() {
    set(await api<Account[]>("accounts"));
  }
  useEffect(() => {
    load()
      .catch((e) => fail(e.message))
      .finally(() => wait(false));
  }, []);
  async function change(person: Account, role: string) {
    const granted = !person.roles.includes(role);
    if (
      !confirm(
        (granted ? "Grant " : "Revoke ") +
          role +
          " for " +
          person.login +
          "? This signs them out.",
      )
    )
      return;
    wait(true);
    fail("");
    try {
      await api("accounts/" + person.id, { role, granted, confirm: true });
      await load();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <p>
        Enabled accounts in your organization. Changes revoke active sessions.
        You cannot edit yourself or grant administrator access.
      </p>
      {busy && <p>Loading accounts…</p>}
      {error && <p role="alert">{error}</p>}
      {people.map((p) => (
        <section key={p.id}>
          <h2>
            {p.name} · {p.login}
          </h2>
          <div className="flex gap-3 flex-wrap">
            {["Manager", "Finance", "IT Support", "HR", "Auditor"].map((r) => (
              <button
                key={r}
                disabled={busy}
                className={p.roles.includes(r) ? "primary" : "link"}
                onClick={() => change(p, r)}
              >
                {p.roles.includes(r) ? "Revoke " : "Grant "}
                {r}
              </button>
            ))}
          </div>
        </section>
      ))}
    </>
  );
}
