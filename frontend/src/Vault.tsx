import { useState, useEffect, type FormEvent } from "react";
import { api } from "./api";
type Source = { name: string; version: string };
type Preview = {
  version: string;
  page: number;
  pages: number[];
  passages: { part: number; text: string }[];
  selected?: number;
};
type Result = {
  verification: string;
  status: string;
  answer: string;
  citations: { source: string; page: number; part: number; version: string }[];
};
export function Vault() {
  const [sources, set] = useState<Source[]>([]),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [answer, show] = useState<Result>(),
    [preview, view] = useState<Preview>();
  async function openPage(version: string, page: number, selected?: number) {
    if (busy) return;
    wait(true);
    fail("");
    view(undefined);
    try {
      const data = await api<Preview>("sources/" + version + "/pages/" + page);
      view({ ...data, selected });
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  async function refresh() {
    set(await api<Source[]>("sources"));
  }
  useEffect(() => {
    refresh().catch((e) => fail(e.message));
  }, []);
  async function run(fn: () => Promise<void>) {
    wait(true);
    fail("");
    show(undefined);
    view(undefined);
    try {
      await fn();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  function upload(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    const file = data.get("file") as File;
    const old = sources.find(
      (s) => s.name.toLowerCase() === file.name.toLowerCase(),
    );
    if (
      !confirm(
        old
          ? "Replace your existing version of " + old.name + "?"
          : "Send this synthetic file to local extraction and embedding?",
      )
    )
      return;
    void run(async () => {
      await api("sources" + (old ? "?replace=" + old.version : ""), data);
      await refresh();
    });
  }
  return (
    <>
      <p>
        Only you can search these files. Use synthetic content only. Extracted
        text goes to local Ollama. Check the cited passage before acting.
      </p>
      <section>
        <h2>Index a document</h2>
        <small>
          Text, Markdown, PDF (up to 3 scanned pages), CSV, DOCX, simple XLSX or
          OCR images · 4 MiB maximum. A matching filename offers replacement.
        </small>
        <form onSubmit={upload}>
          <input
            aria-label="Source file"
            name="file"
            type="file"
            required
            accept=".pdf,.md,.txt,.csv,.docx,.xlsx,.png,.jpeg,.jpg"
          />
          <button className="primary" disabled={busy}>
            Index privately
          </button>
        </form>
      </section>
      {error && <p role="alert">{error}</p>}
      {busy && <p role="status">Working with your private sources…</p>}
      <section>
        <h2>Ask your documents</h2>
        <form
          className="flex items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            const query = new FormData(e.currentTarget).get("query");
            void run(async () => show(await api<Result>("search", { query })));
          }}
        >
          <input
            name="query"
            aria-label="Document question"
            placeholder="Ask a specific question…"
            required
            minLength={2}
            maxLength={400}
          />
          <button className="primary" disabled={busy || !sources.length}>
            Search
          </button>
        </form>
        {answer && (
          <div className="mt-5">
            <p role="status">{answer.answer}</p>
            {answer.status === "abstained" && (
              <small>
                Check the source or ask a more specific question. Review:{" "}
                {answer.verification.replaceAll("_", " ")}.
              </small>
            )}
            {answer.citations.map((c) => (
              <button
                className="link"
                disabled={busy}
                key={c.version}
                onClick={() => openPage(c.version, c.page, c.part)}
              >
                {c.source} · page or sheet {c.page} · passage {c.part} ·{" "}
                {c.version.slice(0, 8)} · View context
              </button>
            ))}
          </div>
        )}
      </section>
      {preview && (
        <section aria-label="Source preview" className="wrap-anywhere">
          <h2>{sources.find((s) => s.version === preview.version)?.name}</h2>
          <small>
            Extracted text · page or sheet {preview.page} · verify against the
            original
          </small>
          {preview.passages.map((p) => (
            <p key={p.part}>
              <strong>#{p.part}</strong>{" "}
              {p.part === preview.selected ? <mark>{p.text}</mark> : p.text}
            </p>
          ))}
          <div className="flex flex-wrap gap-2">
            {preview.pages.length > 1 &&
              preview.pages.map((n) => (
                <button
                  key={n}
                  disabled={busy || preview.page === n}
                  onClick={() => openPage(preview.version, n)}
                >
                  Page {n}
                </button>
              ))}
            <button onClick={() => view(undefined)}>Close preview</button>
          </div>
        </section>
      )}
      <section>
        <h2>My sources</h2>
        {!sources.length && <p>No indexed files yet.</p>}
        {sources.map((s) => (
          <div
            key={s.version}
            className="flex flex-wrap gap-2 items-center justify-between wrap-anywhere"
          >
            <span>
              {s.name}
              <small>Version {s.version.slice(0, 8)}</small>
            </span>
            <button disabled={busy} onClick={() => openPage(s.version, 1)}>
              Preview
            </button>
            <button
              disabled={busy}
              onClick={() => {
                if (confirm("Delete " + s.name + " from your index?"))
                  void run(async () => {
                    await api("sources/remove", {
                      token: s.version,
                      confirm: true,
                    });
                    await refresh();
                  });
              }}
            >
              Delete
            </button>
          </div>
        ))}
      </section>
    </>
  );
}
