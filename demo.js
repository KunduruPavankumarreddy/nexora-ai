"use strict";
// All markup comes from this fixed scenario. No user input or network requests.
const $ = (id) => document.getElementById(id);
const pages = {
  home: ["Overview", "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z"],
  chat: ["AI Copilot", "M3 4h18v13H9l-6 4z M7 9h10 M7 13h6"],
  leave: ["Leave", "M3 5h18v16H3z M7 3v4 M17 3v4 M3 10h18 M8 15l3 3 5-5"],
  finance: ["Expenses", "M3 6h18v14H3z M3 6l14-3v3 M15 11h6v5h-6z"],
  it: [
    "IT support",
    "M3 14v-3a9 9 0 0118 0v3 M3 12h4v6H3z M17 12h4v6h-4z M17 18v2h-5",
  ],
  docs: ["Documents", "M5 3h9l5 5v13H5z M14 3v6h5 M8 13h8 M8 17h6"],
  design: [
    "How it works",
    "M9 3h6v5H9z M12 8v4 M6 16v-4h12v4 M3 16h6v5H3z M15 16h6v5h-6z",
  ],
};
const fresh = () => ({
  leave: 0,
  claim: false,
  ticket: 0,
  question: 0,
  doc: 0,
});
let state = fresh(),
  page = "home",
  pending = null;
const btn = (action, text, style = "") =>
  `<button class="${style}" data-action="${action}">${text}</button>`;
const row = (a, b) =>
  `<div class="row"><span>${a}</span><strong>${b}</strong></div>`;
const card = (title, value, action, text) =>
  `<div class="card"><small>${title}</small><span class="value">${value}</span>${btn(action, text + " →", "text")}</div>`;
const intro = (title, detail) => `<h1>${title}</h1><p>${detail}</p>`;
const choices = () =>
  `<div class="actions">${btn("q0", "My leave balance")}${btn("q1", "Travel reimbursement")}${btn("q2", "VPN not connecting")}${btn("q3", "Find a policy")}</div>`;
const leaveStatus = () => ["Not submitted", "Pending", "Approved"][state.leave];
const available = () => 14 - Number(state.leave > 0);
const ticket = () => ["Not opened", "Open", "Resolved"][state.ticket];
function render() {
  const labels = Object.keys(pages);
  $("nav").innerHTML = labels
    .map(
      (k) =>
        `<a href="#${k}" ${page === k ? 'aria-current="page"' : ""}><svg aria-hidden="true" viewBox="0 0 24 24"><path d="${pages[k][1]}"/></svg>${pages[k][0]}</a>`,
    )
    .join("");
  const active = $("nav").querySelector("[aria-current]");
  if (active) active.scrollIntoView({ block: "nearest", inline: "nearest" });
  const answers = [
    [
      "My leave balance",
      `You have ${available()} working days available to request. Pending leave reserves days; approved leave reduces the remaining balance.`,
      "HR-01 · Synthetic ledger",
      "leave",
      "Open leave",
    ],
    [
      "Travel reimbursement",
      "The domestic travel limit in this example is ₹2,500. Review the amount before submitting.",
      "FIN-01 · Demo travel policy",
      "finance",
      "Review receipt",
    ],
    [
      "VPN not connecting",
      "Check the network connection and restart the VPN client. If the issue persists, review a support ticket. Never send a password.",
      "IT support · Demo guidance",
      "it",
      "Review ticket",
    ],
    [
      "Find a policy",
      "Choose a sample question to see a cited excerpt or a refusal when the source lacks evidence.",
      "Private documents · Simulation",
      "docs",
      "Explore documents",
    ],
  ];
  const [question, answer, ref, target, action] = answers[state.question];
  let html = "";
  if (page === "home")
    html =
      intro(
        "Hello, Ananya",
        "Explore a fictional workday. Your changes stay in this tab until reset or reload.",
      ) +
      `<section class="hero"><h2>How can I help?</h2><p>Choose a prompt to try a scripted response.</p>${choices()}</section>
 <div class="grid">${card("Available leave", available() + " days", "leave", "Request")}${card("Travel claim", state.claim ? "Pending" : "₹2,500", "finance", "Review")}${card("IT ticket", ticket(), "it", "Details")}</div>
 <section><h2>Activity</h2>${row("One-day leave request", leaveStatus())}${row("Domestic travel", state.claim ? "Pending" : "Draft")}${row("VPN support", ticket())}</section>`;
  if (page === "chat")
    html =
      intro(
        "AI Copilot",
        "Prewritten responses illustrate routing. No model is running.",
      ) +
      `<section class="hero"><h2>Try a question</h2>${choices()}</section><section><small>${question}</small><h2>${answer}</h2><p>${ref}</p>${btn(target, action)}</section>`;
  if (page === "leave")
    html =
      intro(
        "Leave",
        "See how confirmation, reservation and manager approval differ.",
      ) +
      `<section><span class="tag">${leaveStatus()}</span><h2>One working day · Paid leave</h2>${row("Entitlement", "24 days")}${row("Remaining", state.leave === 2 ? 13 : 14)}${row("Reserved", Number(state.leave === 1))}${row("Available", available())}<div class="actions">${state.leave === 0 ? btn("request", "Review request") : state.leave === 1 ? btn("approve", "Simulate manager approval") : "Approved in this simulation."}</div></section><p>In the real application only an authorized manager can approve a direct report’s request.</p>`;
  if (page === "finance")
    html =
      intro(
        "Travel expenses",
        "A synthetic receipt with a fixed reimbursement cap. No money moves.",
      ) +
      `<section><span class="tag">${state.claim ? "Pending finance review" : "Draft"}</span><h2>Domestic travel · INR</h2>${row("Receipt total", "₹3,120.67")}${row("Eligible", "₹2,500.00")}${row("Excess", "₹620.67")}${state.claim ? "<p>Demo submission complete.</p>" : btn("claim", "Review claim")}</section>`;
  if (page === "it")
    html =
      intro(
        "IT support",
        "Ticket lifecycle · Simulated employee and support roles.",
      ) +
      `<section><span class="tag">${ticket()}</span><h2>VPN not connecting</h2><p>Check connectivity and restart the VPN client. If that fails, submit a ticket with the symptom only.</p>${state.ticket === 0 ? btn("open", "Review ticket") : state.ticket === 1 ? btn("resolve", "Simulate support resolution") : "Resolved in this simulation."}</section>`;
  if (page === "docs")
    html =
      intro(
        "Document search",
        "One synthetic document. No uploads or external search.",
      ) +
      `<section><h2>Operations handbook</h2><div class="actions">${btn("known", "How long are backups kept?", state.doc ? "secondary" : "")}${btn("unknown", "Who approves deletion?", state.doc ? "" : "secondary")}</div></section>
 <section><span class="tag">${state.doc ? "Insufficient evidence" : "Cited example"}</span>
 ${state.doc ? "<h2>I couldn't verify that from the supplied document.</h2><p>The retention period does not identify an approver.</p>" : "<h2>Atlas backups are retained for 35 days.</h2>"}
 <details><summary>Inspect synthetic citation · Operations handbook, page 1</summary><blockquote>Atlas backups are retained for 35 days.</blockquote></details></section>`;
  if (page === "design")
    html =
      intro(
        "How it works",
        "The real application runs locally. This simulation sends no requests.",
      ) +
      `<section><h2>Request lifecycle</h2><div class="flow"><b>React</b> → <b>FastAPI session</b> → <b>LangGraph</b> → <b>Evidence check</b></div><p>PostgreSQL authorizes business data. Redis accelerates eligible policies. Private retrieval combines MiniLM, Qdrant and BM25. Qwen3 selects evidence, not permissions.</p></section>
 <section><h2>Recorded results</h2>${row("Sanitized Python tests", "234 passed")}${row("Synthetic evidence controls", "102 / 102")}${row("Historical RAG development", "37 / 40")}${row("RAG target", "95% · missed")}<p>Forced evidence checks are not end-to-end accuracy. Earlier human-adjudicated diagnostic: five false refusals out of eight answerable questions. Final human scoring and fresh assessment remain pending. Not production-ready.</p></section>`;
  $("view").innerHTML = html;
}
const actions = {
  request: [
    "Confirm leave request",
    "Reserve one working day for manager review?",
    () => (state.leave = 1),
  ],
  approve: [
    "Confirm simulated approval",
    "Move the reserved day to approved leave?",
    () => (state.leave = 2),
  ],
  claim: [
    "Confirm travel claim",
    "Send ₹2,500 for simulated finance review?",
    () => (state.claim = true),
  ],
  open: [
    "Confirm ticket",
    "Create a synthetic VPN support request?",
    () => (state.ticket = 1),
  ],
  resolve: [
    "Confirm simulated resolution",
    "Mark the demo ticket as resolved?",
    () => (state.ticket = 2),
  ],
  reset: [
    "Reset this demo",
    "Clear all simulated changes in this tab?",
    () => (state = fresh()),
  ],
};
function navigate() {
  const key = location.hash.slice(1);
  page = Object.hasOwn(pages, key) ? key : "home";
  render();
  $("announce").textContent = pages[page][0];
}
function review(k) {
  pending = k;
  $("modalTitle").textContent = actions[k][0];
  $("details").textContent = actions[k][1];
  $("modal").showModal();
}
$("reset").onclick = () => review("reset");
$("cancel").onclick = () => $("modal").close();
$("confirm").onclick = () => {
  if (!pending) return;
  const k = pending;
  pending = null;
  actions[k][2]();
  $("modal").close();
  if (k === "reset") location.hash = "home";
  render();
  $("announce").textContent = "Simulation updated.";
};
$("view").onclick = (e) => {
  const k = e.target.closest("button")?.dataset.action;
  if (!k) return;
  if (Object.hasOwn(actions, k)) return review(k);
  if (/^q[0-3]$/.test(k)) {
    state.question = Number(k[1]);
    location.hash = "chat";
  } else if (k === "known" || k === "unknown") {
    state.doc = Number(k === "unknown");
  } else if (Object.hasOwn(pages, k)) location.hash = k;
  render();
};
window.addEventListener("hashchange", navigate);
if (
  location.protocol === "https:" &&
  location.hostname === "kundurupavankumarreddy.github.io"
) {
  const repo = "https://github.com/KunduruPavankumarreddy/nexora-ai";
  $("source").href = repo;
  $("source").textContent = "Source on GitHub";
  $("docs").href = repo + "/blob/main/docs/portfolio/ARCHITECTURE.md";
} else if (location.protocol !== "file:") {
  $("source").href = "#home";
  $("source").textContent = "Overview";
  $("docs").href = "#design";
  $("docs").textContent = "How it works";
}
navigate();
