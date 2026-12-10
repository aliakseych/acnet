import { ApiError, type ApiClient } from "@/api/client";
import type { Me, PublicConfig } from "@/api/types";
import type { Translator } from "@/i18n";

/** Dependencies every authenticated screen receives from the app shell. */
export type ScreenProps = {
  api: ApiClient;
  t: Translator;
  config: PublicConfig;
  me: Me;
};

/** Maps an API or network failure to a localized message. */
export function errorMessage(t: Translator, error: unknown): string {
  if (error instanceof ApiError) {
    const key: Record<number, string> = {
      400: "errors.validation",
      401: "errors.unauthorized",
      403: "errors.forbidden",
      404: "errors.not_found",
      409: "errors.conflict",
      422: "errors.validation",
    };
    return t(key[error.status] ?? "errors.generic");
  }
  if (error instanceof TypeError) return t("errors.network");
  return t("errors.generic");
}

/** Shared card surface: Telegram theme colors with a parchment-friendly fallback. */
export const cardClass =
  "rounded-2xl border border-black/5 bg-[var(--tg-theme-secondary-bg-color,#ffffff)] p-4 text-[var(--tg-theme-text-color,#1F2A44)] shadow-sm";

/** Primary action button, accented with the brand navy from botconfig. */
export const primaryButtonClass =
  "inline-flex h-10 items-center justify-center rounded-full px-5 text-sm font-medium text-white disabled:opacity-50";

export const inputClass =
  "w-full rounded-xl border border-black/10 bg-transparent px-3 py-2 text-sm text-[var(--tg-theme-text-color,#1F2A44)] outline-none focus-visible:ring-2 focus-visible:ring-[var(--tg-theme-button-color,#14213D)]";

export const headingClass = "font-serif text-2xl font-semibold text-[var(--tg-theme-text-color,#1F2A44)]";
