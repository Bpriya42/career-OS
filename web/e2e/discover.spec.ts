import { expect, test } from "@playwright/test";

// Seed: scripts/e2e_seeds/b1_discover.py (one scan run: 3 worth, 2 maybe, 2 skip, 4 filtered with two reasons,
// one failing board). The service is shared by every spec in one run, so tests that change data run in file order,
// on the desktop project only, and each one touches its own rows.

const row = (page: import("@playwright/test").Page, title: string) =>
  page.locator("[data-testid^=discover-row-]", { hasText: title });

test("Discover shows the scan strip, three groups with counts, and Skip collapsed", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "desktop runs first; later tests change the seeded rows");
  await page.goto("jobs/discover");
  await expect(page.getByTestId("discover-strip")).toContainText("companies ·");
  await expect(page.getByTestId("discover-strip")).toContainText("seen →");
  await expect(page.getByTestId("discover-strip")).toContainText("$0.00");
  await expect(page.getByTestId("discover-scan-now")).toBeVisible();
  await expect(page.getByTestId("discover-count-worth")).toHaveText("3");
  await expect(page.getByTestId("discover-count-maybe")).toHaveText("2");
  await expect(page.getByTestId("discover-count-skip")).toHaveText("2");
  await expect(page.getByTestId("discover-group-skip")).toContainText("kept so you can overrule");
  expect(await page.getByTestId("discover-group-skip").evaluate((el) => (el as HTMLDetailsElement).open)).toBe(false);
  await expect(page.getByTestId("discover-evaluate-all")).toContainText("Evaluate all 3 worth a look · est. $");
  await expect(row(page, "Platform Engineer Discover One")).toContainText("Globex Labs");
  await expect(row(page, "Backend Engineer Discover Two")).toContainText("Reposted · 2nd time");
  await expect(row(page, "AI Engineer Discover Three")).toContainText("Asks 3+ yrs");
  await expect(page.getByTestId("jobs-tab-discover")).toContainText("5");
});

test("Why didn't I see…? shows reasons and Board health shows the failing board", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "desktop runs first; later tests change the seeded rows");
  await page.goto("jobs/discover");
  await expect(page.getByTestId("discover-why-count")).toHaveText("4 filtered out this scan");
  await expect(page.getByTestId("discover-why-reasons")).toContainText("Senior / off-target title");
  await expect(page.getByTestId("discover-why-reasons")).toContainText("Outside your locations");
  await expect(page.getByTestId("discover-boards")).toContainText("Initech Example");
  await expect(page.getByTestId("discover-boards")).toContainText("Not responding");
  await expect(page.getByTestId("discover-retry-all")).toBeVisible();
});

test("the LinkedIn alert panel opens and closes", async ({ page }) => {
  await page.goto("jobs/discover");
  await page.getByTestId("discover-alert-open").click();
  await expect(page.getByTestId("discover-alert")).toContainText("The alert email, as you received it");
  await expect(page.getByTestId("discover-alert")).toContainText("No Google account needed · $0.00");
  await page.getByTestId("discover-alert").getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByTestId("discover-alert")).toHaveCount(0);
});

test("Skip moves a row to the Skip group and Restore brings it back", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "changes data; the phone project reuses the same service");
  await page.goto("jobs/discover");
  await page.getByRole("button", { name: "Skip ML Engineer Discover Five" }).click();
  await expect(page.getByTestId("discover-count-skip")).toHaveText("3");
  await expect(page.getByTestId("discover-count-maybe")).toHaveText("1");
  await page.getByTestId("discover-group-skip").locator("summary").click();
  await page.getByRole("button", { name: "Restore ML Engineer Discover Five" }).click();
  await expect(page.getByTestId("discover-count-skip")).toHaveText("2");
  await expect(page.getByTestId("discover-count-maybe")).toHaveText("2");
});

test("Show filtered lists the filtered rows and Restore moves one to Maybe", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "changes data; the phone project reuses the same service");
  await page.goto("jobs/discover");
  await page.getByTestId("discover-show-filtered").click();
  await expect(page.getByTestId("discover-filtered-list").locator("[data-testid^=discover-filtered-]")).toHaveCount(4);
  await page.getByRole("button", { name: "Restore Engineer London Discover Eleven" }).click();
  await expect(page.getByTestId("discover-why-count")).toHaveText("3 filtered out this scan");
  await expect(page.getByTestId("discover-count-maybe")).toHaveText("3");
  await expect(row(page, "Engineer London Discover Eleven")).toHaveCount(1);
});

test("Retry on the failing board shows Retrying…", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "changes data; the phone project reuses the same service");
  await page.goto("jobs/discover");
  await page.getByRole("button", { name: "Retry Initech Example" }).click();
  await expect(page.getByTestId("discover-boards")).toContainText("Retrying…");
});

test("Evaluate creates a job and opens Decide with the paste-the-JD reason", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "changes data; the phone project reuses the same service");
  await page.goto("jobs/discover");
  await page.getByRole("button", { name: "Evaluate Platform Engineer Discover One" }).click();
  await expect(page).toHaveURL(/\/app\/jobs\/\d+\/decide$/);
  await expect(page.getByTestId("job-review-reasons")).toContainText("Job description could not be read. Paste it in the job page.");
});
