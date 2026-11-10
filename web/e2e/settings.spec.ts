import { expect, test } from "@playwright/test";

test("six model groups show; changing an effort saves and survives a reload", async ({ page }) => {
  await page.goto("settings");
  await expect(page.getByRole("heading", { name: "Settings" })).toBeVisible();
  await expect(page.locator('[data-testid^="models-row-"]')).toHaveCount(6);

  // Only the fake model exists in fake mode, so change the effort instead of the model.
  const effort = page.getByTestId("models-effort-resume");
  const current = await effort.inputValue();
  const target = current === "max" ? "high" : "max";
  await effort.selectOption(target);
  await page.getByTestId("settings-save").click();
  await expect(page.getByTestId("toast")).toHaveText("Settings saved");

  await page.reload();
  await expect(page.getByTestId("models-effort-resume")).toHaveValue(target);
});

test("an invalid retention value shows the service's sentence and saves nothing", async ({ page }) => {
  await page.goto("settings");
  await page.getByText("Developer: runs and tuning").click();
  const field = page.getByTestId("dev-obs.payloadRetentionDays");
  const before = await field.inputValue();
  await field.fill("0");
  await page.getByTestId("settings-save").click();
  await expect(page.getByTestId("settings-developer").getByTestId("settings-errors")).toContainText(
    "obs.payloadRetentionDays must be 1–3650.",
  );
  await page.reload();
  await page.getByText("Developer: runs and tuning").click();
  await expect(page.getByTestId("dev-obs.payloadRetentionDays")).toHaveValue(before);
});

test("the Under the hood checkbox turns the labels on after a save", async ({ page }) => {
  await page.goto("settings");
  await expect(page.getByTestId("hood")).toHaveCount(0);
  const box = page.getByTestId("twin-hood");
  const was = await box.isChecked();
  await box.setChecked(!was);
  await page.getByTestId("settings-save").click();
  await expect(page.getByTestId("toast")).toHaveText("Settings saved");
  await expect(page.getByTestId("hood").first()).toBeVisible({ visible: !was });
  await box.setChecked(was); // leave the shared service as we found it
  await page.getByTestId("settings-save").click();
  if (!was) await expect(page.getByTestId("hood")).toHaveCount(0);
  await page.reload();
  await expect(page.getByTestId("twin-hood")).toBeChecked({ checked: was });
});
