import { expect, test } from "@playwright/test";

const password = "browser-test-password";
const run = Date.now();
const admin = `admin${run}@e2e.test`;

test("the whole journey works against the real backend", async ({ page }) => {
  const problems: string[] = [];
  page.on("response", (r) => r.status() >= 400 && problems.push(`${r.status()} ${r.url()}`));
  page.on("pageerror", (e) => problems.push(e.message));
  page.on("console", (m) => m.type() === "error" && problems.push(m.text()));
  page.on("dialog", (d) => d.accept());
  const shot = (name: string) => page.screenshot({ path: `e2e/shots/${name}.png`, fullPage: true });
  const nav = (name: string) => page.getByRole("navigation").getByRole("link", { name }).click();

  await page.goto("/");
  await page.getByRole("button", { name: "Create a new organisation" }).click();
  await page.getByLabel("Organisation").fill(`E2E ${run}`);
  await page.getByLabel("Email").fill(admin);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();

  await nav("Create workflow");
  await page.getByLabel("Title").fill("Q3 sales review");
  await page.getByLabel("What do you want to know").fill("Why did revenue fall this quarter and what should we do?");
  await page.getByLabel(/Upload CSV/).setInputFiles("../evaluation/datasets/sales_2026.csv");
  await expect(page.getByRole("checkbox", { name: "Use sales_2026.csv" })).toBeChecked();
  await page.getByRole("button", { name: "Inspect" }).click();
  await expect(page.getByText("1,089 rows")).toBeVisible();
  await shot("create");
  await page.getByRole("button", { name: "Submit" }).click();

  await expect(page.getByText("Approval needed")).toBeVisible({ timeout: 30_000 });
  await shot("monitor");
  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByRole("heading", { name: /Q3 sales review completed/ })).toBeVisible({ timeout: 30_000 });

  await page.getByRole("link", { name: /Open report/ }).click();
  await expect(page.frameLocator("iframe").getByRole("heading", { name: "Executive summary" })).toBeVisible();
  await expect(page.frameLocator("iframe").getByText("DRAFT")).toHaveCount(0);
  for (const format of ["PDF", "DOCX", "HTML"]) {
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: `Export ${format}` }).click();
    expect((await download).suggestedFilename()).toBe(`report-v1.${format.toLowerCase()}`);
  }
  await shot("reports");

  await nav("Analytics");
  await expect(page.locator(".recharts-line-curve")).toBeVisible();
  await shot("analytics");

  await nav("Overview");
  await expect(page.locator(".stat", { hasText: "Completed" }).locator("strong")).toHaveText("1");
  await shot("overview");

  await nav("Agents");
  await page.getByRole("row", { name: /strategy/ }).getByRole("button", { name: "Recent runs" }).click();
  await expect(page.getByRole("cell", { name: "fake-test-model" })).toBeVisible();

  await nav("Prompt studio");
  await page.getByLabel("Agent").selectOption("security");
  await page.getByLabel("task", { exact: true }).fill("Judge the request with care.");
  await page.getByLabel("What changed").fill("More careful wording");
  await page.getByRole("button", { name: "Save as new version" }).click();
  await expect(page.getByRole("button", { name: "v2", exact: true })).toBeVisible();
  await page.getByLabel("Select version 1").check();
  await page.getByLabel("Select version 2").check();
  await expect(page.getByRole("heading", { name: "Differences" })).toBeVisible();
  await page.getByRole("button", { name: "Run evaluation" }).click();
  await expect(page.getByRole("cell", { name: "50%" }).first()).toBeVisible({ timeout: 30_000 });
  await page.getByLabel("Start from a scenario").selectOption("override");
  await page.getByRole("button", { name: /Run with v1/ }).click();
  await expect(page.locator(".card", { hasText: "Try one test case" }).locator("pre")).toContainText('"suspicious": false');
  await shot("studio");

  await nav("Audit");
  await expect(page.getByRole("cell", { name: "orchestrator" })).toBeVisible();
  await page.getByRole("button", { name: "Workflow and security events" }).click();
  await expect(page.getByRole("cell", { name: "report.published" })).toBeVisible();

  await nav("Team");
  await page.getByLabel("Email").fill(`emp${run}@e2e.test`);
  await page.getByLabel("Temporary password").fill(password);
  await page.getByRole("button", { name: "Add user" }).click();
  await expect(page.getByRole("cell", { name: `emp${run}@e2e.test` })).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await page.getByLabel("Email").fill(`emp${run}@e2e.test`);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Prompt studio" })).toHaveCount(0);
  await page.goto("/team");
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
  await nav("Reports");
  await expect(page.getByText("Nothing to show yet.")).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await shot("mobile");
  expect(problems).toEqual([]);
});
