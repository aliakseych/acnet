export interface TelegramUser {
  language_code?: string;
}

interface TelegramWebApp {
  initData: string;
  initDataUnsafe?: { user?: TelegramUser };
  colorScheme?: "light" | "dark";
  ready(): void;
  expand(): void;
}

declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp };
  }
}

export interface TelegramContext {
  initData: string;
  telegramLanguage: string | null;
  colorScheme: "light" | "dark";
}

/** Reads Telegram WebApp context. Outside Telegram returns empty initData. */
export function readTelegramContext(win: Window = window): TelegramContext {
  const app = win.Telegram?.WebApp;
  return {
    initData: app?.initData ?? "",
    telegramLanguage: app?.initDataUnsafe?.user?.language_code ?? null,
    colorScheme: app?.colorScheme === "dark" ? "dark" : "light",
  };
}

/** Signals readiness and expands the Mini App to full height. */
export function initTelegramShell(win: Window = window): void {
  const app = win.Telegram?.WebApp;
  if (!app) return;
  app.ready();
  app.expand();
}
