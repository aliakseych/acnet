import { describe, expect, it } from "vitest";
import { LANGUAGES, DEFAULT_LANGUAGE, createTranslator, resolveLanguage } from "./index";
import en from "./en.json";
import uz from "./uz.json";
import ru from "./ru.json";
import kaa from "./kaa.json";
import tg from "./tg.json";
import kk from "./kk.json";
import ky from "./ky.json";

const catalogs: Record<string, Record<string, string>> = { uz, ru, en, kaa, tg, kk, ky };

describe("i18n catalogs", () => {
  it("covers exactly the seven contract languages with uz as default", () => {
    expect([...LANGUAGES]).toEqual(["uz", "ru", "en", "kaa", "tg", "kk", "ky"]);
    expect(DEFAULT_LANGUAGE).toBe("uz");
  });

  it.each(LANGUAGES)("%s has the same keys as en", (lang) => {
    expect(Object.keys(catalogs[lang]).sort()).toEqual(Object.keys(en).sort());
  });

  it.each(LANGUAGES)("%s has no empty values", (lang) => {
    for (const [key, value] of Object.entries(catalogs[lang])) {
      expect(value.trim(), key).not.toBe("");
    }
  });

  it.each(LANGUAGES)("%s keeps the placeholders of en", (lang) => {
    const placeholders = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
    for (const [key, value] of Object.entries(en)) {
      expect(placeholders(catalogs[lang][key]), key).toEqual(placeholders(value));
    }
  });
});

describe("resolveLanguage", () => {
  it("prefers the saved user locale over the Telegram language code", () => {
    expect(resolveLanguage({ userLocale: "kk", telegramCode: "ru" })).toBe("kk");
  });

  it("falls back to the Telegram language code, matching the base tag", () => {
    expect(resolveLanguage({ telegramCode: "ru-RU" })).toBe("ru");
  });

  it("falls back to the default for unknown or missing codes", () => {
    expect(resolveLanguage({ telegramCode: "fr" })).toBe("uz");
    expect(resolveLanguage({})).toBe("uz");
  });
});

describe("createTranslator", () => {
  it("interpolates named params", () => {
    const t = createTranslator("en");
    expect(t("mailboxes.addressPreview", { address: "a@b.uz" })).toContain("a@b.uz");
  });

  it("returns the key when it is missing", () => {
    const t = createTranslator("ky");
    expect(t("does.not.exist")).toBe("does.not.exist");
  });
});
