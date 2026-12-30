import { General } from "./General";
import { Accounts } from "./Accounts";
import { Vault } from "./Vault";
import { useState, useEffect, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import {
  PanelsTopLeft,
  CalendarDays,
  BookOpen,
  MessagesSquare,
  Wallet,
  LifeBuoy,
  ClipboardCheck,
  ChartColumn,
  Activity,
  ShieldCheck,
  Moon,
  Sun,
  LogOut,
  ArrowUp,
  ArrowUpRight,
  Layers3,
  Menu,
  FileUp,
  Check,
  type LucideIcon,
} from "lucide-react";
import {
  api,
  type Profile,
  type Proposal,
  type Answer,
  type Balance,
  type Row,
} from "./api";
import "./style.css";

const sections: [string, string, LucideIcon, string?][] = [
  ["home", "Overview", PanelsTopLeft],
  ["chat", "AI Copilot", MessagesSquare],
  ["general", "General AI", BookOpen],
  ["policies", "Knowledge base", BookOpen],
  ["leave", "Leave", CalendarDays],
  ["expenses", "Expenses", Wallet],
  ["invoice", "Invoice analysis", FileUp],
  ["vault", "Private documents", FileUp],
  ["accounts", "User roles", ShieldCheck, "admin"],
  ["queue", "Support queue", LifeBuoy, "support"],
  ["settings", "Settings", Moon],
  ["tickets", "IT support", LifeBuoy],
  ["leave-inbox", "Leave approvals", ClipboardCheck, "approve_leave"],
  ["expense-inbox", "Expense approvals", ClipboardCheck, "approve_expense"],
  ["analytics", "Department", ChartColumn, "department"],
  ["history", "Copilot activity", MessagesSquare],
  ["evaluation", "Evaluation", ChartColumn, "admin"],
  ["metrics", "Monitoring", Activity, "admin"],
  ["audit", "Audit log", ShieldCheck, "audit"],
];
const money = (n: number) =>
  new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(
    n / 100,
  );
const label = (k: string) => k.replaceAll("_", " ");
function display(k: string, v: unknown) {
  return ["amount", "eligible", "excess"].includes(k)
    ? money(Number(v))
    : String(v ?? "—");
}
function Brand() {
  return (
    <div className="brand">
      <Layers3 size={30} /> Nexora <span>AI</span>
    </div>
  );
}
function App() {
  const [auth, setAuth] = useState({ sso: false, local: true });
  const [dark, theme] = useState(localStorage.theme === "dark");
  const [user, setUser] = useState<Profile | null>(null),
    [ready, setReady] = useState(false),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.theme = dark ? "dark" : "light";
  }, [dark]);
  useEffect(() => {
    api<typeof auth>("auth-options")
      .then(setAuth)
      .catch(() => fail("Authentication service unavailable"));
    const expire = () => setUser(null);
    window.addEventListener("expired", expire);
    api<Profile>("me")
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setReady(true));
    return () => window.removeEventListener("expired", expire);
  }, []);
  async function signIn(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fields = new FormData(e.currentTarget);
    const login = String(fields.get("login") ?? "");
    if (!/^[a-z0-9-]{1,64}$/.test(login)) {
      fail(
        "Use 1–64 lowercase letters, digits or hyphens. No spaces or email addresses.",
      );
      return;
    }
    if (Array.from(String(fields.get("password") ?? "")).length > 256) {
      fail("The password must be 256 characters or fewer.");
      return;
    }
    wait(true);
    fail("");
    try {
      await api("login", Object.fromEntries(fields));
      setUser(await api("me"));
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  if (!ready) return <main>Opening workspace…</main>;
  if (!user)
    return (
      <div className="login">
        <form onSubmit={signIn}>
          <Brand />
          <h1>Welcome back</h1>
          <p>Sign in to Nexora Technologies</p>
          {auth.sso && (
            <a className="primary block rounded-lg my-4" href="/api/sso/start">
              Organization sign-in
            </a>
          )}
          {auth.local && (
            <>
              <label>
                Username
                <input
                  name="login"
                  autoComplete="username"
                  autoCapitalize="none"
                  spellCheck={false}
                  required
                />
              </label>
              <label>
                Password
                <input
                  name="password"
                  type="password"
                  autoComplete="current-password"
                  required
                />
              </label>
              {error && <p role="alert">{error}</p>}
              <button className="primary w-full" disabled={busy}>
                {busy ? "Signing in…" : "Sign in"} <ArrowUpRight size={18} />
              </button>
            </>
          )}
          <small>Internal workspace · Synthetic demo</small>
        </form>
      </div>
    );
  return (
    <Workspace
      user={user}
      toggle={() => theme(!dark)}
      dark={dark}
      exit={() => setUser(null)}
    />
  );
}

function Workspace({
  user,
  toggle,
  dark,
  exit,
}: {
  user: Profile;
  toggle: () => void;
  dark: boolean;
  exit: () => void;
}) {
  const [tab, setTab] = useState("home"),
    [open, menu] = useState(false),
    [page, paginate] = useState(1),
    [revision, reload] = useState(0);
  const [rows, setRows] = useState<Row[]>([]),
    [balance, setBalance] = useState<Balance>(),
    [data, setData] = useState<Record<string, unknown>>({});
  const [pending, setPending] = useState<Proposal>(),
    [error, fail] = useState(""),
    [notice, notify] = useState(""),
    [busy, wait] = useState(false),
    [loading, load] = useState(false);
  const [query, type] = useState(""),
    [history, append] = useState<(Answer & { q: string; ms: number })[]>([]);
  const links = sections.filter(
    (x) => !x[3] || user.permissions.includes(x[3]),
  );
  const title = links.find((x) => x[0] === tab)?.[1];
  function go(name: string) {
    setTab(name);
    menu(false);
    paginate(1);
    fail("");
    notify("");
    setPending(undefined);
    setRows([]);
    setData({});
    type("");
    reload((x) => x + 1);
  }
  useEffect(() => {
    let active = true;
    load(true);
    async function read() {
      if (["home", "leave"].includes(tab)) {
        const b = await api<Balance>("balance");
        if (active) setBalance(b);
      }
      if (["analytics", "metrics", "evaluation"].includes(tab)) {
        const d = await api<Record<string, unknown>>(tab);
        if (active) setData(d);
      } else if (
        ![
          "settings",
          "accounts",
          "vault",
          "general",
          "chat",
          "invoice",
        ].includes(tab)
      ) {
        const r = await api<Row[]>(
          "records/" + (tab === "home" ? "leave" : tab) + "?page=" + page,
        );
        if (active) setRows(r);
      }
    }
    read()
      .catch((e) => {
        if (active) fail(e.message);
      })
      .finally(() => {
        if (active) load(false);
      });
    return () => {
      active = false;
    };
  }, [tab, page, revision]);
  async function run(fn: () => Promise<void>) {
    if (busy) return;
    wait(true);
    fail("");
    notify("");
    try {
      await fn();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  function ask(q: string) {
    if (!q.trim()) return;
    go("chat");
    void run(async () => {
      const start = performance.now();
      const a = await api<Answer>("chat", { query: q });
      append((h) => [
        { ...a, q, ms: Math.round(performance.now() - start) },
        ...h,
      ]);
      setPending(a.proposal);
    });
  }
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    void run(async () =>
      setPending(
        await api<Proposal>(tab, tab === "invoice" ? f : Object.fromEntries(f)),
      ),
    );
  }
  function action(path: string, body: object) {
    void run(async () => {
      const r = await api<{ kind?: string; id: number; status: string }>(
        path,
        body,
      );
      notify((r.kind ?? "Request") + " #" + r.id + " · " + r.status);
      setPending(undefined);
      reload((x) => x + 1);
    });
  }
  const composer = (
    <form
      className="composer"
      onSubmit={(e) => {
        e.preventDefault();
        ask(query);
      }}
    >
      <input
        required
        aria-label="Ask Copilot"
        maxLength={400}
        value={query}
        onChange={(e) => type(e.target.value)}
        placeholder={
          tab === "tickets"
            ? "Describe your device, network or login issue…"
            : "Ask about leave, expenses or IT support…"
        }
      />
      <button aria-label="Send" disabled={busy}>
        <ArrowUp />
      </button>
    </form>
  );
  return (
    <div className="shell">
      <aside className={open ? "shown" : ""}>
        <Brand />
        <nav>
          {links.map(([id, name, Icon]) => (
            <button
              key={id}
              disabled={busy}
              aria-current={id === tab ? "page" : undefined}
              onClick={() => go(id)}
            >
              <Icon size={19} />
              {name}
            </button>
          ))}
        </nav>
        <div className="account">
          <b>{user.name}</b>
          <small>Synthetic workspace</small>
          <button
            onClick={() =>
              run(async () => {
                await api("logout", {});
                exit();
              })
            }
          >
            <LogOut size={17} />
            Sign out
          </button>
        </div>
      </aside>
      <div className="content">
        <header>
          <button
            className="mobile"
            aria-label="Menu"
            onClick={() => menu(!open)}
          >
            <Menu />
          </button>
          <span>Nexora Technologies</span>
          <span className="muted">/</span>
          {title}
          <button
            className="ml-auto"
            onClick={toggle}
            aria-label="Toggle theme"
          >
            {dark ? <Sun /> : <Moon />}
          </button>
        </header>
        <main>
          <h1>
            {tab === "home" ? "Hello, " + user.name.split(" ")[0] : title}
          </h1>
          {tab === "home" && <p>Here’s your employee workspace for today.</p>}
          {error && <p role="alert">{error}</p>}
          {notice && <section role="status">{notice}</section>}
          {(busy || loading) && <p aria-live="polite">Working…</p>}
          {["home", "chat", "tickets"].includes(tab) && (
            <section className="hero">
              <h2>
                <Layers3 />
                {tab === "tickets"
                  ? "Troubleshoot with Copilot"
                  : "How can I help?"}
              </h2>
              {composer}
              <div className="flex gap-2 flex-wrap">
                {[
                  "My leave balance",
                  "Travel reimbursement",
                  "VPN not connecting",
                ].map((q) => (
                  <button
                    disabled={busy}
                    className="chip"
                    key={q}
                    onClick={() => ask(q)}
                  >
                    {q}
                  </button>
                ))}
              </div>
            </section>
          )}
          {balance && ["home", "leave"].includes(tab) && (
            <section>
              <div className="flex justify-between items-center flex-wrap">
                <h2>Paid leave · {balance.year}</h2>
                {tab === "home" && (
                  <button className="link" onClick={() => go("leave")}>
                    Request leave <ArrowUpRight size={17} />
                  </button>
                )}
              </div>
              <div className="grid grid-cols-3 gap-2">
                {["Remaining", "Reserved", "Available"].map((name, i) => (
                  <div key={name}>
                    <small>{name}</small>
                    <strong>
                      {
                        [
                          balance.remaining,
                          balance.reserved,
                          balance.available,
                        ][i]
                      }
                    </strong>
                  </div>
                ))}
              </div>
              <progress value={balance.available} max={balance.entitlement} />
              <small>
                {balance.source} · {balance.entitlement} days per year
              </small>
              {tab === "leave" && <p>{balance.policy}</p>}
            </section>
          )}
          {tab === "leave" && (
            <section>
              <h2>New request</h2>
              <form
                className="flex gap-4 items-end flex-wrap"
                onSubmit={submit}
              >
                <label>
                  From
                  <input type="date" name="start" required />
                </label>
                <label>
                  Through
                  <input type="date" name="end" required />
                </label>
                <button className="primary" disabled={busy}>
                  Review dates
                </button>
              </form>
            </section>
          )}
          {tab === "accounts" && <Accounts />}
          {tab === "settings" && (
            <section>
              <h2>{user.name}</h2>
              <p>
                Current permissions: {user.permissions.map(label).join(", ")}
              </p>
              <button className="link" onClick={toggle}>
                Use {dark ? "light" : "dark"} theme
              </button>
              <button
                className="link"
                onClick={() => {
                  append([]);
                  notify(
                    "Local chat cleared. Server activity receipts are retained.",
                  );
                }}
              >
                Clear chat in this tab
              </button>
              <button
                className="link"
                disabled={busy}
                onClick={() => {
                  if (
                    confirm(
                      "Sign out of every Nexora session, including this one?",
                    )
                  )
                    void run(async () => {
                      await api("logout-all", { confirm: true });
                      exit();
                    });
                }}
              >
                Sign out everywhere
              </button>
            </section>
          )}
          {tab === "general" && <General />}
          {tab === "vault" && <Vault />}
          {tab === "invoice" && (
            <section>
              <h2>Domestic travel</h2>
              <p>
                Upload a synthetic receipt with an invoice number, “Category:
                Domestic travel” and “Total: INR 3120.67”. Text, PDF or OCR
                image · up to 4 MiB.
              </p>
              <form onSubmit={submit}>
                <input
                  aria-label="Invoice"
                  type="file"
                  name="file"
                  accept=".txt,.md,.pdf,.png,.jpg,.jpeg"
                  required
                />
                <button className="primary" disabled={busy}>
                  Analyze invoice
                </button>
              </form>
            </section>
          )}
          {tab === "expenses" && (
            <button className="primary mt-5" onClick={() => go("invoice")}>
              New travel claim
            </button>
          )}
          {pending && (
            <section className="proposal">
              <h2>Review {pending.kind}</h2>
              <dl>
                {Object.entries(pending.details)
                  .filter(([k]) => !["policy_id", "currency"].includes(k))
                  .map(([k, v]) => (
                    <div key={k}>
                      <dt>{label(k)}</dt>
                      <dd>{display(k, v)}</dd>
                    </div>
                  ))}
              </dl>
              <div className="flex gap-4">
                <button
                  disabled={busy}
                  className="primary"
                  onClick={() =>
                    action("confirm", { token: pending.token, confirm: true })
                  }
                >
                  <Check size={18} />
                  Confirm submission
                </button>
                <button onClick={() => setPending(undefined)}>Dismiss</button>
              </div>
            </section>
          )}
          {tab === "chat" &&
            history.map((a, i) => (
              <section key={history.length - i}>
                <small>{a.q}</small>
                <h2>{a.answer}</h2>
                {a.data && <Summary data={a.data} />}
                <p>{a.sources.join(" · ")}</p>
                <small>
                  {a.steps.join(" → ")} · {a.ms} ms · {label(a.verification)}
                </small>
                <div className="flex flex-wrap gap-2">
                  {[true, false].map((helpful) => (
                    <button
                      key={String(helpful)}
                      disabled={busy}
                      onClick={() =>
                        run(async () => {
                          await api("feedback/" + a.message_id, { helpful });
                          notify("Feedback saved");
                        })
                      }
                    >
                      {helpful ? "Helpful" : "Not helpful"}
                    </button>
                  ))}
                </div>
                <button className="link" onClick={() => ask(a.q)}>
                  Ask again
                </button>
              </section>
            ))}
          {tab === "chat" && !history.length && !busy && (
            <p>
              Ask about your records or a policy title. Chat stays in this tab
              until sign-out or reload.
            </p>
          )}
          {tab === "evaluation" && (
            <p>
              Frozen synthetic evaluations · not live production accuracy. The
              quality gate also checks explanation accuracy separately from
              arithmetic.
            </p>
          )}
          {tab === "metrics" && <ModelInventory />}
          {tab === "history" && (
            <p>
              Only route and verification receipts are retained here. Full
              answers stay in your current tab.
            </p>
          )}
          {["analytics", "metrics", "evaluation"].includes(tab) && (
            <section>
              <Summary data={data} />
            </section>
          )}
          {![
            "settings",
            "accounts",
            "vault",
            "general",
            "chat",
            "invoice",
            "metrics",
            "analytics",
            "evaluation",
          ].includes(tab) && (
            <section>
              <h2>{tab === "home" ? "Recent leave" : title + " records"}</h2>
              {!loading && !rows.length && <p>No records on this page.</p>}
              {tab === "policies" ? (
                rows.map((r) => (
                  <details key={r.code}>
                    <summary>
                      {r.code} · {r.title}
                    </summary>
                    <p>{r.body}</p>
                  </details>
                ))
              ) : (
                <div className="overflow-x-auto">
                  <table>
                    <thead>
                      <tr>
                        {columns(rows).map((k) => (
                          <th key={k}>{label(k)}</th>
                        ))}
                        {(tab.endsWith("inbox") ||
                          ["leave", "tickets", "queue"].includes(tab)) && (
                          <th>Actions</th>
                        )}
                      </tr>
                    </thead>
                    <tbody>
                      {rows.slice(0, tab === "home" ? 3 : 25).map((r) => (
                        <tr key={r.id}>
                          {columns(rows).map((k) => (
                            <td key={k}>{display(k, r[k])}</td>
                          ))}
                          {(tab === "tickets" || tab === "queue") && (
                            <td>
                              {(tab === "tickets"
                                ? r.status === "open"
                                  ? ["escalated"]
                                  : []
                                : r.status === "in_progress"
                                  ? ["resolved"]
                                  : ["in_progress", "resolved"]
                              ).map((status) => (
                                <button
                                  key={status}
                                  className="link"
                                  disabled={busy}
                                  onClick={() => {
                                    if (
                                      confirm(
                                        "Mark ticket #" +
                                          r.id +
                                          " " +
                                          label(status) +
                                          "?",
                                      )
                                    )
                                      action("tickets/" + r.id, {
                                        status,
                                        confirm: true,
                                      });
                                  }}
                                >
                                  {status === "escalated"
                                    ? "Escalate"
                                    : status === "resolved"
                                      ? "Resolve"
                                      : "Start work"}
                                </button>
                              ))}
                            </td>
                          )}
                          {tab.endsWith("inbox") && (
                            <td>
                              {["approved", "rejected"].map((d) => (
                                <button
                                  className="link"
                                  disabled={busy}
                                  key={d}
                                  onClick={() => {
                                    if (
                                      confirm(
                                        "Mark request #" + r.id + " " + d + "?",
                                      )
                                    )
                                      action(
                                        "decision/" +
                                          tab.split("-")[0] +
                                          "/" +
                                          r.id,
                                        { decision: d },
                                      );
                                  }}
                                >
                                  {d === "approved" ? "Approve" : "Reject"}
                                </button>
                              ))}
                            </td>
                          )}
                          {tab === "leave" && (
                            <td>
                              {r.status === "pending" && (
                                <button
                                  className="link"
                                  onClick={() => {
                                    if (confirm("Cancel request?"))
                                      action("cancel/" + r.id, {
                                        confirm: true,
                                      });
                                  }}
                                >
                                  Cancel
                                </button>
                              )}
                            </td>
                          )}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {tab !== "home" && (page > 1 || rows.length === 25) && (
                <div className="flex gap-4 mt-4 items-center">
                  <button
                    disabled={page === 1 || loading}
                    onClick={() => paginate(page - 1)}
                  >
                    Previous
                  </button>
                  {page}
                  <button
                    disabled={rows.length < 25 || loading}
                    onClick={() => paginate(page + 1)}
                  >
                    Next
                  </button>
                </div>
              )}
            </section>
          )}
        </main>
      </div>
    </div>
  );
}
function columns(rows: Row[]) {
  return Object.keys(rows[0] ?? {}).filter(
    (k) =>
      !["employee_id", "policy_id", "invoice_id", "created_at"].includes(k) ||
      (k === "created_at" && (rows[0]?.event || rows[0]?.outcome)),
  );
}
function ModelInventory() {
  const [inventory, setInventory] = useState<Record<string, boolean>>();
  const [unavailable, setUnavailable] = useState(false);
  useEffect(() => {
    let active = true;
    api<Record<string, boolean>>("models")
      .then((result) => {
        if (active) setInventory(result);
      })
      .catch(() => {
        if (active) setUnavailable(true);
      });
    return () => {
      active = false;
    };
  }, []);
  return (
    <section>
      <h2>Local models</h2>
      {unavailable ? (
        <p role="status">
          Inventory unavailable. Record lookups are independent of Ollama.
        </p>
      ) : inventory ? (
        <dl>
          {Object.entries(inventory).map(([name, present]) => (
            <div key={name}>
              <dt>{label(name)}</dt>
              <dd>{present ? "Installed" : "Not installed"}</dd>
            </div>
          ))}
        </dl>
      ) : (
        <p role="status">Checking local models…</p>
      )}
    </section>
  );
}
function Summary({ data }: { data: Record<string, unknown> }) {
  return (
    <>
      {Object.entries(data).map(([key, v]) => (
        <div key={key}>
          <h2 className="capitalize">{label(key)}</h2>
          {key === "tasks" && Array.isArray(v) ? (
            v.map((task: Answer, i: number) => (
              <div key={i}>
                <strong>{label(task.steps[1])}</strong>
                {task.data && <Summary data={task.data} />}
                <small>{task.sources.join(" · ")}</small>
              </div>
            ))
          ) : Array.isArray(v) ? (
            v.map((r, i) => (
              <div key={i}>
                {r.id && "#" + r.id + " · "}
                {r.status}{" "}
                {r.count != null
                  ? "· " + r.count
                  : r.amount != null
                    ? "· " + money(r.amount)
                    : ""}
                {r.total ? " / " + r.total : ""}
                {r.count != null && (
                  <progress
                    value={r.count}
                    max={r.total ?? v.reduce((n, x) => n + x.count, 0)}
                  />
                )}
              </div>
            ))
          ) : (
            <strong>{String(v)}</strong>
          )}
        </div>
      ))}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
