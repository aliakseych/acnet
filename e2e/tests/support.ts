import { expect, type Page } from "@playwright/test";

/** Fails when the page overflows horizontally at the current viewport. */
export async function expectNoHorizontalOverflow(page: Page): Promise<void> {
  const viewport = page.viewportSize();
  if (!viewport) throw new Error("viewport is not set for this project");
  const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(scrollWidth, "document scrollWidth must fit the viewport").toBeLessThanOrEqual(viewport.width);
}
