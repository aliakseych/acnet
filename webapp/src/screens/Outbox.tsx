import { useEffect, useState } from "react";
import type { Outbound } from "@/api/types";
import { cardClass, errorMessage, headingClass, type ScreenProps } from "./common";

export default function Outbox({ api, t, config }: ScreenProps) {
  const [items, setItems] = useState<Outbound[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const navy = config.brand.colors.navy;

  useEffect(() => {
    api
      .getOutbound()
      .then(setItems)
      .catch((error: unknown) => setLoadError(errorMessage(t, error)));
  }, [api, t]);

  return (
    <section className="flex flex-col gap-4 p-4">
      <header>
        <h1 className={headingClass}>{t("outbound.title")}</h1>
        <p className="text-sm opacity-70">{t("outbound.description")}</p>
      </header>

      {loadError && <p role="alert" className="text-sm text-red-700">{loadError}</p>}
      {items && items.length === 0 && <p className="text-sm opacity-70">{t("outbound.empty")}</p>}

      <ul className="flex flex-col gap-3">
        {items?.map((o) => (
          <li key={o.id} className={`${cardClass} flex flex-col gap-1`}>
            <div className="flex items-start justify-between gap-2">
              <span className="break-all font-medium">{o.subject || "—"}</span>
              <span className="shrink-0 rounded-full px-2 py-0.5 text-xs" style={{ background: config.brand.colors.parchment, color: navy }}>
                {t(`outbound.status.${o.status}`)}
              </span>
            </div>
            <span className="text-sm">{t("outbound.to", { to: o.to })}</span>
            <span className="break-all text-xs opacity-70">{o.mailbox_address}</span>
            {o.files.length > 0 && <span className="text-xs opacity-70">{t("outbound.files", { count: o.files.length })}</span>}
            <time className="text-xs opacity-60" dateTime={o.created_at}>
              {new Date(o.created_at).toLocaleString()}
            </time>
          </li>
        ))}
      </ul>
    </section>
  );
}
