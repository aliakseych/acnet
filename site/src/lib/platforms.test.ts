import { existsSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import botconfig from "../../../config/botconfig.json";
import { platformLogos } from "./platforms";

const publicDir = join(import.meta.dirname, "..", "..", "public");

describe("platform logos", () => {
  it("has one logo entry per enabled provider in botconfig", () => {
    const enabled = Object.entries(botconfig.providers)
      .filter(([, p]) => p.enabled)
      .map(([id]) => id)
      .sort();
    expect(platformLogos.map((p) => p.id).sort()).toEqual(enabled);
  });

  it("every logo file exists in the public directory", () => {
    for (const logo of platformLogos) {
      expect(existsSync(join(publicDir, logo.src)), logo.src).toBe(true);
    }
  });

  it("titles come from botconfig, not hardcoded copy", () => {
    for (const logo of platformLogos) {
      expect(logo.title).toBe(botconfig.providers[logo.id as keyof typeof botconfig.providers].title);
    }
  });
});
