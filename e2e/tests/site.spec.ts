import { expect, test } from "@playwright/test";
import { expectNoHorizontalOverflow } from "./support";
import { SITE_URL } from "./urls";
import en from "../../site/src/i18n/en.json" with { type: "json" };

const MISSING = en["legal.missing"];

test.describe("site", () => {
  test("home page", async ({ page }) => {
    await page.goto(`${SITE_URL}/`);
    const h1 = page.locator("h1").first();
    await expect(h1).toBeVisible();
    await expect(h1).not.toHaveText("");
    await expectNoHorizontalOverflow(page);
    await expect(page).toHaveScreenshot("site-home.png", { maxDiffPixelRatio: 0.02, animations: "disabled" });
  });

  test("russian home page", async ({ page }) => {
    await page.goto(`${SITE_URL}/ru/`);
    const h1 = page.locator("h1").first();
    await expect(h1).toBeVisible();
    await expect(h1).not.toHaveText("");
    await expectNoHorizontalOverflow(page);
    await expect(page).toHaveScreenshot("site-ru-home.png", { maxDiffPixelRatio: 0.02, animations: "disabled" });
  });

  test("english custom domain page", async ({ page }) => {
    await page.goto(`${SITE_URL}/en/custom-domain`);
    const h1 = page.locator("h1").first();
    await expect(h1).toBeVisible();
    await expect(h1).not.toHaveText("");
    await expectNoHorizontalOverflow(page);
    await expect(page).toHaveScreenshot("site-en-custom-domain.png", { maxDiffPixelRatio: 0.02, animations: "disabled" });
  });

  test("russian privacy page has real text", async ({ page }) => {
    await page.goto(`${SITE_URL}/ru/legal/privacy`);
    await expect(page.locator("h1").first()).toBeVisible();
    const paragraphs = page.locator("main p");
    const real = paragraphs.filter({ hasNotText: MISSING });
    await expect(real.first()).toBeVisible();
    expect(await real.count()).toBeGreaterThan(0);
    await expectNoHorizontalOverflow(page);
    await expect(page).toHaveScreenshot("site-ru-privacy.png", { maxDiffPixelRatio: 0.02, animations: "disabled" });
  });
});
