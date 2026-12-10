import en from "./en.json";
import uz from "./uz.json";
import ru from "./ru.json";
import kaa from "./kaa.json";
import tg from "./tg.json";
import kk from "./kk.json";
import ky from "./ky.json";

export const LANGUAGES = ["uz", "ru", "en", "kaa", "tg", "kk", "ky"] as const;
export type Lang = (typeof LANGUAGES)[number];
export const DEFAULT_LANGUAGE: Lang = "uz";

export type Catalog = Record<string, string>;

const CATALOGS: Record<Lang, Catalog> = { uz, ru, en, kaa, tg, kk, ky };

export interface ResolveInput {
  userLocale?: string | null;
  telegramCode?: string | null;
}

function toSupported(tag: string | null | undefined): Lang | null {
  if (!tag) return null;
  const base = tag.toLowerCase().split(/[-_]/)[0];
  return (LANGUAGES as readonly string[]).includes(base) ? (base as Lang) : null;
}

/** Saved user locale wins, then Telegram language_code, then default. */
export function resolveLanguage(input: ResolveInput): Lang {
  return toSupported(input.userLocale) ?? toSupported(input.telegramCode) ?? DEFAULT_LANGUAGE;
}

export type Translator = (key: string, params?: Record<string, string | number>) => string;

function interpolate(template: string, params?: Record<string, string | number>): string {
  if (!params) return template;
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in params ? String(params[name]) : match,
  );
}

export function createTranslator(lang: Lang): Translator {
  const primary = CATALOGS[lang];
  const fallback = CATALOGS.en;
  return (key, params) => {
    const template = primary[key] ?? fallback[key];
    if (template === undefined) return key;
    return interpolate(template, params);
  };
}
