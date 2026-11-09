import { expect, test } from "@playwright/test";
import { apiBase } from "./helpers";

test("the service answers /health on the configured port", async ({ request }) => {
  const res = await request.get(`${apiBase()}/health`);
  expect(res.ok()).toBe(true);
});

test("the header shows six nav items, the status strip and the nothing-sent line", async ({ page }, info) => {
  await page.goto("today");
  await expect(page).toHaveTitle("twin · Today");
  await expect(page.getByTestId("shell-status")).toContainText("Nothing sent · nothing submitted");
  await expect(page.getByTestId("status-agent")).toHaveText("Agent idle");
  await expect(page.getByTestId("status-spend")).toContainText("AI spend $");
  if (info.project.name === "desktop") {
    await expect(page.getByTestId("shell-nav").getByRole("link")).toHaveCount(6);
  }
});

test("nav switches sections and sets aria-current", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "the header nav is hidden on phone; the tab bar covers it");
  await page.goto("today");
  const nav = page.getByTestId("shell-nav");
  await expect(nav.getByRole("link", { name: "Today" })).toHaveAttribute("aria-current", "page");
  for (const [label, path, title] of [
    ["Jobs", /\/app\/jobs\/discover$/, "twin · Jobs"],
    ["People", /\/app\/people$/, "twin · People"],
    ["Interviews", /\/app\/interviews$/, "twin · Interviews"],
    ["Insights", /\/app\/insights$/, "twin · Insights"],
    ["Memory", /\/app\/memory$/, "twin · Memory"],
  ] as const) {
    await nav.getByRole("link", { name: label }).click();
    await expect(page).toHaveURL(path);
    await expect(page).toHaveTitle(title);
    await expect(nav.getByRole("link", { name: label })).toHaveAttribute("aria-current", "page");
    await expect(nav.locator('[aria-current="page"]')).toHaveCount(1);
  }
});

test("the header Settings button opens Settings (desktop)", async ({ page }, info) => {
  test.skip(info.project.name !== "desktop", "hidden on phone");
  await page.goto("today");
  await page.getByTestId("header-settings").click();
  await expect(page).toHaveURL(/\/app\/settings$/);
  await expect(page.getByRole("heading", { name: "Settings" })).toBeVisible();
});

test("theme: Dark sets data-theme and survives a reload", async ({ page }) => {
  await page.goto("today");
  await page.getByTestId("shell-theme-dark").click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.getByTestId("shell-theme-system").click();
  await expect(page.locator("html")).not.toHaveAttribute("data-theme", /.*/);
});

test("phone shows the tab bar and hides the header Settings button; desktop the reverse", async ({ page }, info) => {
  await page.goto("today");
  if (info.project.name === "phone") {
    await expect(page.getByTestId("shell-tabbar")).toBeVisible();
    await expect(page.getByTestId("header-settings")).toBeHidden();
    await page.getByTestId("tab-more").click();
    await page.getByTestId("more-settings").click();
    await expect(page).toHaveURL(/\/app\/settings$/);
    await expect(page.getByTestId("tab-more")).toHaveAttribute("aria-current", "page");
  } else {
    await expect(page.getByTestId("shell-tabbar")).toBeHidden();
    await expect(page.getByTestId("header-settings")).toBeVisible();
  }
});
