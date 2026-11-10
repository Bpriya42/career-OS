// WP A13: truth view and contest panel. Seed: scripts/e2e_seeds/a3_truth.py (one ready job with one invented bullet).
// The contest changes the shared service's data once, so the test that does it runs on desktop only.
import { expect, test, type Page } from "@playwright/test";
import { apiBase } from "./helpers";

async function jobId(page: Page, title: string): Promise<number> {
  await page.goto("today"); // sets the session cookie
  const res = await page.request.get(`${apiBase()}/jobs`);
  expect(res.ok()).toBe(true);
  const jobs = (await res.json()).jobs as { id: number; title: string }[];
  const hit = jobs.find((j) => j.title === title);
  expect(hit, `seeded job "${title}"`).toBeTruthy();
  return hit!.id;
}

test("the red line shows its three actions and blocks the download", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "reads state the next test changes");
  const id = await jobId(page, "Seeded Truth Role");
  await page.goto(`jobs/${id}/prepare`);
  await expect(page.getByTestId("truth-legend")).toContainText("green traced");
  await expect(page.getByTestId("truth-legend")).toContainText("red no source");
  const red = page.locator('[data-testid^="truth-line-"][data-class="no_source"]');
  await expect(red).toHaveCount(1);
  await expect(red).toContainText("No source in your Master Resume or lane files. Download is blocked.");
  await expect(red.getByRole("button", { name: /Remove line/ })).toBeVisible();
  await expect(red.getByRole("button", { name: "Replace with closest true bullet" })).toBeVisible();
  await expect(red.getByRole("button", { name: "I have this experience" })).toBeVisible();
  await expect(page.getByTestId("job-download")).toBeDisabled();
  await expect(page.getByTestId("gaps-panel")).toContainText("Honest gaps");
});

test("I have this experience → Not on my Master Resume yet → Add: the line turns green and the download unlocks", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "changes shared service data once");
  const id = await jobId(page, "Seeded Truth Role");
  await page.goto(`jobs/${id}/prepare`);
  await page.getByRole("button", { name: "I have this experience" }).click();
  await page.getByTestId("contest-what").fill("Parsed HL7 v2 messages and mapped them to FHIR resources for a patient intake service");
  await page.getByTestId("contest-where").selectOption({ label: "Not on my Master Resume yet" });
  await page.getByTestId("contest-check").click();
  await expect(page.getByTestId("contest-panel")).toHaveAttribute("data-state", "new_fact", { timeout: 20_000 });
  await expect(page.getByTestId("contest-addition-meta")).toContainText("added by you today");
  await page.getByTestId("contest-add").click();
  await expect(page.getByTestId("toast")).toContainText("Every line traced. Download unlocked.", { timeout: 30_000 });
  await expect(page.locator('[data-class="no_source"]')).toHaveCount(0);
  await expect(page.getByTestId("job-truth-status")).toContainText("Every line traced");
  await expect(page.getByTestId("job-download")).toBeEnabled();
  // The dated bullet in the fake Twin copy is asserted by service/tests/api/test_contests_api.py (no API exposes
  // the Twin file's text, and the temp Twin folder is not known to this process).
  await expect(page.getByTestId("gaps-panel")).toBeVisible();
});
