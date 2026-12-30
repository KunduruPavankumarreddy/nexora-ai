import { useState } from "react";
import { api } from "./api";

type Result = { kind: "calculation" | "explanation"; answer: string };

export function General() {
  const [result, show] = useState<Result>();
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  return (
    <section>
      <h2>Learn or calculate</h2>
      <p>
        Ask about a public concept or calculate an expression. No access to
        records, documents or tools. Do not include private information.
      </p>
      <form
        className="composer"
        onSubmit={async (e) => {
          e.preventDefault();
          if (busy) return;
          const query = String(new FormData(e.currentTarget).get("query"));
          wait(true);
          show(undefined);
          fail("");
          try {
            show(await api<Result>("general", { query }));
          } catch (err) {
            fail((err as Error).message);
          } finally {
            wait(false);
          }
        }}
      >
        <input
          name="query"
          aria-label="General question"
          placeholder="Explain a database index or calculate 24 * 7"
          minLength={2}
          maxLength={400}
          disabled={busy}
          required
          onChange={() => {
            show(undefined);
            fail("");
          }}
        />
        <button disabled={busy}>Ask</button>
      </form>
      {error && <p role="alert">{error}</p>}
      <div role="status">
        {busy && "Working locally…"}
        {result && (
          <>
            <small>
              {result.kind === "calculation"
                ? "Exact calculation"
                : "Local AI explanation · Not verified against sources"}
            </small>
            <p>{result.answer}</p>
          </>
        )}
      </div>
    </section>
  );
}
