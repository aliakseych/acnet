import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { ApiError } from "@/api/client";
import type { Me, ProviderId, ProviderInfo } from "@/api/types";
import { Button } from "@/components/kit/tactile-button";
import type { Translator } from "@/i18n";
import { cardClass, errorMessage, headingClass, inputClass, type ScreenProps } from "./common";

export type OnboardingProps = ScreenProps & { onMeChange: (me: Me) => void };

// Placeholders for the consent sentence; split on them so the links stay real elements.
const TOS_MARK = "\u0001";
const PRIVACY_MARK = "\u0002";

function verifyErrorMessage(t: Translator, error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "invalid_credentials") return t("errors.invalid_credentials");
    if (error.code === "provider_unavailable") return t("errors.provider_unavailable");
  }
  return errorMessage(t, error);
}

function consentLine(t: Translator): ReactNode[] {
  const sentence = t("onboarding.agree", { tos: TOS_MARK, privacy: PRIVACY_MARK });
  return sentence.split(/([\u0001\u0002])/).map((part, i) => {
    if (part === TOS_MARK) return <a key={i} href="#/legal/tos" className="underline">{t("legal.tos")}</a>;
    if (part === PRIVACY_MARK) return <a key={i} href="#/legal/privacy" className="underline">{t("legal.privacy")}</a>;
    return <span key={i}>{part}</span>;
  });
}

export default function Onboarding({ api, t, onMeChange }: OnboardingProps) {
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [provider, setProvider] = useState<ProviderId | "">("");
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [university, setUniversity] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    api
      .getProviders()
      .then((list) => {
        if (!alive) return;
        setProviders(list);
        setProvider(list[0]?.id ?? "");
      })
      .catch((error: unknown) => {
        if (alive) setLoadError(errorMessage(t, error));
      });
    return () => {
      alive = false;
    };
  }, [api, t]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const hemisUniversity = university.trim();
    if (!provider || !login.trim() || !password || (provider === "hemis" && !hemisUniversity)) {
      setFormError(t("errors.validation"));
      return;
    }
    setBusy(true);
    setFormError(null);
    try {
      const me = await api.verify({
        provider,
        login: login.trim(),
        password,
        ...(provider === "hemis" ? { hemis_university: hemisUniversity } : {}),
      });
      setPassword("");
      onMeChange(me);
    } catch (error) {
      setFormError(verifyErrorMessage(t, error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="flex flex-col gap-5 px-5 pb-10 pt-6">
      <header className="flex flex-col gap-2">
        <h1 className={headingClass}>{t("onboarding.title")}</h1>
        <p className="text-sm text-muted-foreground">{t("onboarding.description")}</p>
      </header>

      {loadError ? (
        <p role="alert" className="text-sm text-danger">
          {loadError}
        </p>
      ) : null}

      <form onSubmit={submit} className={`${cardClass} flex flex-col gap-4`}>
        <div className="flex flex-col gap-1.5">
          <label htmlFor="onboarding-provider" className="text-sm font-medium">
            {t("onboarding.provider")}
          </label>
          <select
            id="onboarding-provider"
            className={inputClass}
            value={provider}
            onChange={(event) => setProvider(event.target.value as ProviderId)}
          >
            {providers.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="onboarding-login" className="text-sm font-medium">
            {t("onboarding.login")}
          </label>
          <input
            id="onboarding-login"
            className={inputClass}
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            value={login}
            onChange={(event) => setLogin(event.target.value)}
          />
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="onboarding-password" className="text-sm font-medium">
            {t("onboarding.password")}
          </label>
          <input
            id="onboarding-password"
            type="password"
            className={inputClass}
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </div>

        {provider === "hemis" ? (
          <div className="flex flex-col gap-1.5">
            <label htmlFor="onboarding-university" className="text-sm font-medium">
              {t("onboarding.hemisUniversity")}
            </label>
            <input
              id="onboarding-university"
              className={inputClass}
              value={university}
              onChange={(event) => setUniversity(event.target.value)}
            />
            <p className="text-xs text-muted-foreground">{t("onboarding.hemisUniversityHint")}</p>
          </div>
        ) : null}

        {formError ? (
          <p role="alert" className="text-sm text-danger">
            {formError}
          </p>
        ) : null}

        <Button type="submit" size="lg" className="w-full" disabled={busy || providers.length === 0}>
          {busy ? t("onboarding.verifying") : t("onboarding.submit")}
        </Button>
      </form>

      <p className="text-xs text-muted-foreground">{t("onboarding.privacyNote")}</p>
      <p className="text-xs text-muted-foreground">{consentLine(t)}</p>
    </section>
  );
}
