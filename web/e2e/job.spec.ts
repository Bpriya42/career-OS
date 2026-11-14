// WP A11: the job page. Seed: scripts/e2e_seeds/a2_job_page.py (one ready job, one needs_review job).
// The service is shared by both projects and runs in file order, so the specs that change a job run on desktop only
// and last; the read-only specs do not depend on what those change.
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

test("the stepper shows each step's state from the service; the Decide tiles are filled", async ({ page }, info) => {
  const id = await jobId(page, "Seeded Ready Role");
  await page.goto(`jobs/${id}/decide`);
  await expect(page.getByTestId("job-title")).toHaveText("Seeded Ready Role");
  await expect(page.getByTestId("job-meta")).toContainText("Globex Labs");
  await expect(page.getByTestId("job-back")).toHaveText("‹ Jobs");
  await expect(page.getByTestId("ui-step-decide")).toContainText("Done");
  // A ready resume at or above the threshold completes Prepare (TP §4.3 steps), so Reach is next.
  if (info.project.name === "desktop") { // the phone run comes after the edit test, which re-scores this resume
    await expect(page.getByTestId("ui-step-prepare")).toContainText("Done");
    await expect(page.getByTestId("ui-step-reach")).toContainText("Now");
  }
  await expect(page.getByTestId("ui-step-followup")).toContainText("—");
  for (const t of ["eligibility", "capability", "preference", "access", "action"]) {
    await expect(page.getByTestId(`job-tile-${t}`)).toBeVisible();
  }
  await expect(page.getByTestId("job-tile-eligibility")).toContainText("Pass · 4/4");
  await expect(page.getByTestId("job-tile-capability")).toContainText("72–80");
  await expect(page.getByTestId("job-tile-access")).toContainText("Cold");
  await page.getByTestId("ui-step-reach").click();
  await expect(page).toHaveURL(new RegExp(`/app/jobs/${id}/reach$`));
  await expect(page.getByText("Reach arrives with People.")).toBeVisible();
});

test("a bare /app/jobs/<id> opens the job's next step", async ({ page }) => {
  const id = await jobId(page, "Seeded Ready Role");
  await page.goto(`jobs/${id}`);
  await expect(page).toHaveURL(new RegExp(`/app/jobs/${id}/(prepare|reach|apply)$`));
  await expect(page.getByTestId("job-title")).toBeVisible();
});

test("Generate anyway moves a needs-review job through the build to ready", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "changes shared service data once");
  const id = await jobId(page, "Seeded Review Role");
  await page.goto(`jobs/${id}/decide`);
  await expect(page.getByTestId("job-tile-eligibility")).toContainText("Unclear");
  await page.getByTestId("job-action-approve").click();
  await expect(page.getByTestId("job-action-approve")).toHaveCount(0);
  await page.getByTestId("ui-step-prepare").click();
  await expect(page.getByTestId("job-score-panel")).toBeVisible({ timeout: 20_000 });
});

test("Prepare shows score, page fill, keyword coverage and an enabled Download PDF", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "reads state the next test changes");
  const id = await jobId(page, "Seeded Ready Role");
  await page.goto(`jobs/${id}/prepare`);
  await expect(page.getByTestId("job-score")).toContainText("88");
  await expect(page.getByTestId("job-score-line")).toHaveText("1 page · 97% full · keywords 84%");
  await expect(page.getByTestId("job-truth-status")).toContainText("Every line traced");
  await expect(page.getByTestId("job-download")).toBeEnabled();
  await page.getByTestId("job-kit-toggle").click();
  await expect(page.getByTestId("job-kit")).toContainText("Application kit");
  const [dl] = await Promise.all([page.waitForEvent("download"), page.getByTestId("job-download").click()]);
  expect(dl.suggestedFilename()).toMatch(/\.pdf$/);
});

test("adding an invented metric in the editor blocks the download", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "changes shared service data once");
  const id = await jobId(page, "Seeded Ready Role");
  await page.goto(`jobs/${id}/prepare`);
  await page.getByTestId("job-edit-open").click();
  const tex = page.getByTestId("job-tex");
  const src = await tex.inputValue();
  await tex.fill(src.replace("\\end{itemize}", "  \\item Invented 99\\% metric.\n\\end{itemize}"));
  await page.getByTestId("job-save").click();
  await expect(page.getByTestId("job-edit-result")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByTestId("job-download")).toBeDisabled();
  await expect(page.getByTestId("job-download")).toHaveText("Download PDF (blocked)");
  await expect(page.getByTestId("job-truth-status")).toContainText("no source");
});
