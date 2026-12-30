import { test, expect } from "@playwright/test";
// Run only against a fresh disposable demo with a password supplied by the harness.
test("employee → manager → employee", async ({ page }) => {
  test.setTimeout(90000);
  const password = process.env.NEXORA_DEMO_PASSWORD;
  if (!password)
    throw Error("Only run against a disposable demo with NEXORA_DEMO_PASSWORD");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  async function signIn(login: string) {
    await page.getByLabel("Username").fill(login);
    await page.getByLabel("Password").fill(password!);
    await button("Sign in").click();
    await expect(page.getByText("Remaining", { exact: true })).toBeVisible();
  }
  await page.goto("/");
  let attempts = 0;
  page.on("request", (req) => {
    if (new URL(req.url()).pathname === "/api/login") attempts++;
  });
  await page.getByLabel("Username").fill("Employee ");
  await page.getByLabel("Password").fill("synthetic");
  await button("Sign in").click();
  await expect(page.getByRole("alert")).toContainText("No spaces");
  await page.getByLabel("Username").fill("employee");
  await page.getByLabel("Password").fill("x".repeat(257));
  await button("Sign in").click();
  await expect(page.getByRole("alert")).toContainText("256 characters");
  expect(attempts).toBe(0);
  await signIn("employee");
  await expect(page.getByText("14", { exact: true }).first()).toBeVisible();
  if (process.env.NEXORA_SCREENSHOT)
    await page.screenshot({ path: "test-results/synthetic-overview.png" });
  await button("General AI").click();
  await page.getByLabel("General question").fill("Calculate 37 * 6");
  await button("Ask").click();
  await expect(page.getByRole("status")).toContainText("222");
  if (process.env.NEXORA_LIVE_SEARCH === "true") {
    await page.getByLabel("General question").fill("Explain a database index");
    await button("Ask").click();
    await expect(page.getByRole("status")).toContainText(
      "Not verified against sources",
      { timeout: 29000 },
    );
  }
  await button("Overview").click();
  const receipt = page.waitForResponse(
    (r) =>
      new URL(r.url()).pathname === "/api/chat" &&
      r.request().method() === "POST",
  );
  await button("My leave balance").click();
  const { message_id: messageId } = await (await receipt).json();
  expect(Number.isSafeInteger(messageId)).toBe(true);
  await expect(page.getByText(/14 paid leave days/)).toBeVisible();
  await button("Helpful").click();
  await expect(page.getByRole("status")).toContainText("Feedback saved");
  await page
    .getByLabel("Ask Copilot")
    .fill("My leave balance and my expense status");
  await button("Send").click();
  await expect(
    page.getByText("Latest expense claims", { exact: false }).first(),
  ).toBeVisible();
  await expect(page.getByText(/NaN/)).toHaveCount(0);
  if (process.env.NEXORA_LIVE_SEARCH === "true") {
    test.setTimeout(180000);
    await button("Private documents").click();
    await page
      .getByLabel("Source file")
      .setInputFiles("../samples/rag/operations.pdf");
    page.once("dialog", (d) => d.accept());
    await button("Index privately").click();
    await expect(button("Preview")).toBeVisible({ timeout: 75000 });
    await page
      .getByLabel("Document question")
      .fill("How long is the Atlas backup retention period?");
    await button("Search").click();
    await page
      .getByRole("button", { name: /View context/ })
      .click({ timeout: 94000 });
    await expect(page.locator("mark")).toContainText("35 days");
    await button("Page 2").click();
    await expect(
      page.getByRole("region", { name: "Source preview" }),
    ).toContainText("maintenance");
    page.once("dialog", (d) => d.accept());
    await button("Delete").click();
    await expect(page.getByText("No indexed files yet.")).toBeVisible();
  }
  await button("Copilot activity").click();
  // Match this request, not another HR read from an earlier benchmark.
  const activityRow = page.getByRole("row").filter({
    has: page.getByRole("cell", { name: String(messageId), exact: true }),
  });
  await expect(
    activityRow.getByRole("cell", { name: "hr · record_checked", exact: true }),
  ).toBeVisible();
  await button("Leave").click();
  const year = new Date().getUTCFullYear();
  // November and December are unoccupied in a fresh seed.
  let day = new Date(Math.max(Date.UTC(year, 10, 1), Date.now()));
  while (
    [0, 6].includes(day.getUTCDay()) ||
    (day.getUTCMonth() === 11 && day.getUTCDate() === 25)
  )
    day.setUTCDate(day.getUTCDate() + 1);
  const iso = day.toISOString().slice(0, 10);
  await page.getByLabel("From", { exact: true }).fill(iso);
  await page.getByLabel("Through").fill(iso);
  await button("Review dates").click();
  await button("Confirm submission").click();
  await expect(page.getByRole("status")).toContainText("pending");
  await button("Sign out").click();
  await signIn("manager");
  await button("Leave approvals").click();
  page.once("dialog", (d) => d.accept());
  await button("Approve").first().click();
  await expect(page.getByRole("status")).toContainText("approved");
  await button("Department").click();
  await expect(page.getByText("125", { exact: true })).toBeVisible();
  await button("Sign out").click();
  await signIn("employee");
  await expect(page.getByText("13", { exact: true }).first()).toBeVisible();
  await button("Invoice analysis").click();
  await page
    .locator("input[type=file]")
    .setInputFiles("../samples/invoice.txt");
  await button("Analyze invoice").click();
  await expect(page.getByText(/2,500.00/)).toBeVisible();
  await button("Confirm submission").click();
  await expect(page.getByRole("status")).toContainText("pending");
  await button("IT support").click();
  await button("VPN not connecting").click();
  await button("Confirm submission").click();
  await expect(page.getByRole("status")).toContainText("open");
  await button("Sign out").click();
  await signIn("finance");
  await button("Expense approvals").click();
  page.once("dialog", (d) => d.accept());
  await button("Approve").first().click();
  await expect(page.getByRole("status")).toContainText("approved");
  await button("Sign out").click();
  await signIn("support");
  await button("Support queue").click();
  page.once("dialog", (d) => d.accept());
  await button("Resolve").first().click();
  await expect(page.getByRole("status")).toContainText("resolved");
  await button("Sign out").click();
  await signIn("hr");
  await button("Knowledge base").click();
  await expect(page.locator("summary").first()).toBeVisible();
  await expect(button("Support queue")).toHaveCount(0);
  await button("Sign out").click();
  await signIn("auditor");
  await button("Audit log").click();
  await expect(page.locator("tbody tr").first()).toBeVisible();
  await expect(button("User roles")).toHaveCount(0);
  await button("Sign out").click();
  await signIn("admin");
  await button("User roles").click();
  await expect(button("Revoke Finance")).toBeVisible();
  await button("Evaluation").click();
  await expect(page.getByText("business-v1")).toBeVisible();
  await expect(page.getByText(/RAG correctness/)).toBeVisible();
  await button("Monitoring").click();
  await expect(page.getByText("helpful", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Local models" }),
  ).toBeVisible();
  await button("Settings").click();
  page.once("dialog", (d) => d.accept());
  await button("Sign out everywhere").click();
  await signIn("employee");
  await page.setViewportSize({ width: 390, height: 844 });
  await button("Menu").click();
  await button("Leave").click();
  await expect(button("Review dates")).toBeVisible();
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
    .toBeLessThanOrEqual(390);
});
