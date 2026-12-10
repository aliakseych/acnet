import { describe, expect, it } from "vitest";
import botconfig from "../../../config/botconfig.json";
import { defaultLang, languages, messages } from "./index";

describe("i18n dictionaries", () => {
  it("config languages match the site languages with uz as default", () => {
    expect([...languages]).toEqual(botconfig.languages);
    expect(defaultLang).toBe(botconfig.default_language);
  });

  it("every language has exactly the same keys as the default language", () => {
    const base = Object.keys(messages[defaultLang]).sort();
    for (const lang of languages) {
      expect(Object.keys(messages[lang]).sort(), lang).toEqual(base);
    }
  });

  it("no translated string is empty", () => {
    for (const lang of languages) {
      for (const [key, value] of Object.entries(messages[lang])) {
        expect(value.trim().length, `${lang}.${key}`).toBeGreaterThan(0);
      }
    }
  });
});
