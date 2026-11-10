import { expect, test } from "@playwright/test";

// Seed: scripts/e2e_seeds/a1_jobs.py (6 jobs + 3 imported rows). The service is shared by every spec in one run,
// so tests that change data run in file order and each one only touches its own rows.

test("In progress lists every open job and Open goes to the next step", async ({ page }) => {
  await page.goto("jobs/in-progress");
  const rows = page.getByTestId("jobs-inprogress").locator(".item");
  await expect(rows.first()).toBeVisible();
  const n = await rows.count();
  expect(n).toBeGreaterThanOrEqual(2);
  await expect(page.getByTestId("jobs-tab-in-progress")).toContainText(new RegExp(`(?<!\\d)${n}(?!\\d)`));
  await expect(rows.filter({ hasText: "Platform Engineer Seed One" })).toHaveCount(1);
  await expect(rows.filter({ hasText: "Backend Engineer Seed Two" })).toHaveCount(1);
  await expect(page.getByTestId("jobs-inprogress")).toContainText("Next: Decide");
  await expect(page.getByTestId("jobs-inprogress")).toContainText("Needs review");
  await page.getByRole("link", { name: /Open Backend Engineer Seed Two/ }).click();
  await expect(page).toHaveURL(/\/app\/jobs\/\d+\/reach$|\/app\/jobs\/\d+\/prepare$/);
});

test("Applied shows day 9", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "desktop runs first; later specs change the seeded rows");
  await page.goto("jobs/applied");
  await expect(page.getByTestId("jobs-applied")).toContainText("Applied · day 9");
});

test("the Set status panel moves a row", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "changes data; the phone project reuses the same service");
  await page.goto("jobs/applied");
  await expect(page.getByTestId("setstatus-count")).toHaveText("3");
  const row = page.getByTestId("jobs-setstatus").locator(".item").first();
  await row.getByRole("combobox").selectOption("Withdrew");
  await row.getByRole("button", { name: /Set status/ }).click();
  await expect(page.getByTestId("toast")).toHaveText("Moved to Closed.");
  await expect(page.getByTestId("setstatus-count")).toHaveText("2");
});

test("Board: seven columns, Rejected asks where from", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "changes data; the phone project reuses the same service");
  await page.goto("jobs/board");
  await expect(page.locator("[data-testid^=board-col-]")).toHaveCount(7);
  const card = page.locator("[data-testid^=board-card-]", { hasText: "Umbrella Example" });
  await card.getByRole("combobox").selectOption("rejected");
  await expect(page.getByRole("dialog", { name: "Rejected from?" })).toBeVisible();
  await page.getByRole("radio", { name: "After screen" }).check();
  await page.getByTestId("jobs-outcome-confirm").click();
  await expect(page.getByTestId("board-col-rejected")).toContainText("Rejected after screen");
  await expect(page.getByTestId("board-col-rejected").locator("[data-testid^=board-card-]", { hasText: "Umbrella Example" })).toHaveCount(1);
});

test("Board: Offer accepted lands in Closed", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "changes data; the phone project reuses the same service");
  await page.goto("jobs/board");
  const card = page.locator("[data-testid^=board-card-]", { hasText: "Hooli Example" });
  await card.getByRole("combobox").selectOption("offer");
  await expect(page.getByRole("dialog", { name: "Offer outcome?" })).toBeVisible();
  await page.getByRole("radio", { name: "Accepted" }).check();
  await page.getByTestId("jobs-outcome-confirm").click();
  await expect(page.locator("[data-testid^=board-card-]", { hasText: "Hooli Example" })).toHaveCount(0);
  await expect(page.getByTestId("board-closed-toggle")).toContainText("Closed (");
  await page.getByTestId("board-closed-toggle").click();
  await expect(page.getByTestId("board-closed")).toContainText("Hooli Example");
});

test("Insights shows the funnel panel", async ({ page }) => {
  await page.goto("insights");
  await expect(page.getByTestId("funnel-panel")).toContainText("Funnel, last 30 days");
  await expect(page.getByTestId("funnel-bars")).toBeVisible();
  await expect(page.getByTestId("funnel-reading")).toBeVisible();
  await expect(page.getByText("More insights arrive later.")).toBeVisible();
});

test("phone: the board scrolls sideways and the Move to menu works by tap", async ({ page }, info) => {
  test.skip(info.project.name !== "phone", "phone only");
  await page.goto("jobs/board");
  const scroll = page.getByTestId("board-scroll");
  const overflow = await scroll.evaluate((el) => el.scrollWidth > el.clientWidth);
  expect(overflow).toBe(true);
  await scroll.evaluate((el) => el.scrollTo({ left: el.scrollWidth }));
  expect(await scroll.evaluate((el) => el.scrollLeft)).toBeGreaterThan(0);
  await scroll.evaluate((el) => el.scrollTo({ left: 0 }));
  const card = page.locator("[data-testid^=board-card-]", { hasText: "Soylent Example" });
  await card.getByRole("combobox").scrollIntoViewIfNeeded();
  await card.getByRole("combobox").selectOption("rejected");
  await page.getByRole("radio", { name: "After interview" }).check();
  await page.getByTestId("jobs-outcome-confirm").tap();
  await expect(page.getByTestId("board-col-rejected")).toContainText("Soylent Example");
});
