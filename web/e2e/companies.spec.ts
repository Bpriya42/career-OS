import { expect, test } from "@playwright/test";

// The fake service has no Node scan and no network boards: "Find job boards" ends with either a preview
// (every name unresolved) or a plain failure sentence. Both are asserted; neither is waited on for long.

test("companies table shows the seeded companies with tier select and board chips", async ({ page }) => {
  await page.goto("jobs/companies");
  const row = page.getByRole("row", { name: /Cobalt Example/ });
  await expect(row).toBeVisible();
  await expect(row.getByRole("combobox", { name: "Tier for Cobalt Example" })).toHaveValue("A");
  await expect(page.getByRole("row", { name: /Ember Example/ })).toContainText("Found on next scan");
  await expect(page.getByRole("row", { name: /Fjord Example/ })).toContainText("not responding");
});

test("changing a tier saves and survives a reload", async ({ page }) => {
  await page.goto("jobs/companies");
  const select = page.getByRole("combobox", { name: "Tier for Delta Example" });
  const before = await select.inputValue();
  const target = before === "C" ? "A" : "C";
  const saved = page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes("/companies/"));
  await select.selectOption(target);
  await saved;
  await page.reload();
  await expect(page.getByRole("combobox", { name: "Tier for Delta Example" })).toHaveValue(target);
  const restored = page.waitForResponse((r) => r.request().method() === "PATCH" && r.url().includes("/companies/"));
  await page.getByRole("combobox", { name: "Tier for Delta Example" }).selectOption(before); // restore
  await restored;
  await expect(page.getByRole("combobox", { name: "Tier for Delta Example" })).toHaveValue(before);
});

test("suggestions can be added and dismissed", async ({ page }, info) => {
  // Both projects share one service and the seed is consumed, so each project uses its own two rows.
  const [add, dismiss] = info.project.name === "phone" ? ["Jasper", "Kestrel"] : ["Garnet", "Harbor"];
  await page.goto("jobs/companies");
  const seen = page.getByTestId("companies-sug-seen");
  await expect(seen).toContainText(`${add} Example`);
  await expect(seen).toContainText("roles seen");
  await page.getByRole("button", { name: `Add ${add} Example` }).click();
  await expect(page.getByRole("row", { name: new RegExp(`${add} Example`) })).toBeVisible();
  await expect(seen).not.toContainText(`${add} Example`);
  await page.getByRole("button", { name: `Dismiss ${dismiss} Example` }).click();
  await expect(seen).not.toContainText(`${dismiss} Example`);
  await page.reload();
  await expect(page.getByTestId("companies-sug-seen")).not.toContainText(`${dismiss} Example`);
  await expect(page.getByTestId("companies-sug-funded")).toContainText("Series A");
});

test("Find job boards ends in a preview or a plain sentence with Retry", async ({ page }) => {
  await page.goto("jobs/companies");
  await expect(page.getByTestId("companies-find")).toBeDisabled();
  await page.getByLabel("Company names, one per line").fill("Prairie Example\nBluebonnet Example\nTrinity Example");
  await page.getByTestId("companies-find").click();
  const preview = page.getByTestId("companies-preview");
  const failed = page.getByTestId("companies-find-error");
  await expect(preview.or(failed)).toBeVisible({ timeout: 25_000 });
  if (await failed.isVisible()) {
    await expect(failed.getByRole("button", { name: "Retry" })).toBeVisible();
  } else {
    await expect(preview).toContainText("Prairie Example");
    await page.getByTestId("companies-cancel").click();
    await expect(page.getByTestId("companies-find")).toBeVisible();
  }
});

test("Settings › Scan saves times and filters and they survive a reload", async ({ page }) => {
  await page.goto("settings");
  const times = page.getByTestId("scan-times");
  const years = page.getByTestId("scan-yearsOfExperience");
  const was = { times: await times.inputValue(), years: await years.inputValue() };
  await times.fill("06:30, 12:00");
  await page.getByTestId("scan-titlesInclude").fill("AI Engineer, ML Engineer");
  await years.fill("2");
  await page.getByTestId("scan-aboveBand").selectOption("hide");
  await page.getByTestId("settings-save").click();
  await expect(page.getByTestId("toast")).toHaveText("Settings saved");
  await page.reload();
  await expect(page.getByTestId("scan-times")).toHaveValue("06:30, 12:00");
  await expect(page.getByTestId("scan-titlesInclude")).toHaveValue("AI Engineer, ML Engineer");
  await expect(page.getByTestId("scan-aboveBand")).toHaveValue("hide");
  await expect(page.getByTestId("scan-companies-line")).toContainText("tracked companies");
  // leave the shared service as we found it
  await page.getByTestId("scan-times").fill(was.times.split(",").join(", "));
  await page.getByTestId("scan-titlesInclude").fill("");
  await page.getByTestId("scan-yearsOfExperience").fill(was.years);
  await page.getByTestId("scan-aboveBand").selectOption("label");
  await page.getByTestId("settings-save").click();
  await expect(page.getByTestId("toast")).toHaveText("Settings saved");
});

test("an invalid scan time shows the service's sentence and saves nothing", async ({ page }) => {
  await page.goto("settings");
  const before = await page.getByTestId("scan-times").inputValue();
  await page.getByTestId("scan-times").fill("25:99");
  await page.getByTestId("settings-save").click();
  await expect(page.getByTestId("settings-scan").getByTestId("settings-errors")).toContainText("scan.times");
  await page.reload();
  await expect(page.getByTestId("scan-times")).toHaveValue(before);
});
