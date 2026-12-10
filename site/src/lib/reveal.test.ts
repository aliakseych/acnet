import { describe, expect, it } from "vitest";
import { isInViewport } from "./reveal";

describe("isInViewport", () => {
  it("is true when any part of the element is inside the viewport", () => {
    expect(isInViewport({ top: 100, bottom: 200 }, 800)).toBe(true);
    expect(isInViewport({ top: -50, bottom: 10 }, 800)).toBe(true);
  });

  it("is false when the element is fully below or above the viewport", () => {
    expect(isInViewport({ top: 900, bottom: 1000 }, 800)).toBe(false);
    expect(isInViewport({ top: -300, bottom: -10 }, 800)).toBe(false);
  });
});
