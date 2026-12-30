export type Profile = { name: string; permissions: string[] };
export type Proposal = {
  kind: string;
  token: string;
  details: Record<string, string | number>;
};
export type Answer = {
  message_id: number;
  answer: string;
  sources: string[];
  steps: string[];
  verification: string;
  proposal?: Proposal;
  data?: Record<string, unknown>;
};
export type Row = Record<string, string | number>;
export type Balance = {
  remaining: number;
  available: number;
  reserved: number;
  entitlement: number;
  year: number;
  source: string;
  policy: string;
};
let rotating: Promise<Response> | undefined;
export async function api<T>(
  path: string,
  body?: object,
  retry = true,
): Promise<T> {
  const upload = body instanceof FormData;
  const response = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: {
      "X-Nexora": "1",
      ...(!upload && body ? { "Content-Type": "application/json" } : {}),
    },
    body: upload ? body : JSON.stringify(body),
    signal: AbortSignal.timeout(
      path.startsWith("sources") || path === "search" ? 95000 : 30000,
    ),
  });
  if (response.status === 401 && retry && path !== "login") {
    rotating ??= fetch("/api/refresh", {
      method: "POST",
      headers: { "X-Nexora": "1" },
      body: "{}",
      signal: AbortSignal.timeout(10000),
    }).finally(() => (rotating = undefined));
    if ((await rotating).ok) return api<T>(path, body, false);
    window.dispatchEvent(new Event("expired"));
  }
  const result = await response.json();
  if (!response.ok) throw new Error(result.detail ?? "Request failed");
  return result;
}
