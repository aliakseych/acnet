// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { Me } from "@/api/types";
import Institution from "../Institution";
import { config, makeApi, t } from "./fixtures";

afterEach(cleanup);

const base: Me = { id: "u1", telegram_id: 42, locale: "en", verified: true, provider: "kundalik" };

function renderWith(me: Me) {
  render(<Institution api={makeApi()} t={t} config={config} me={me} />);
}

describe("Institution screen", () => {
  it("shows the empty state when no institution is connected", () => {
    renderWith({ ...base, verified: false });

    expect(screen.getByText(t("institution.none"))).toBeTruthy();
  });

  it("explains the pending setup and has no domain yet", () => {
    renderWith({ ...base, institution: { id: "i1", name: "200-maktab", provider: "kundalik", status: "pending" } });

    expect(screen.getByText("200-maktab")).toBeTruthy();
    expect(screen.getByText(t("institution.status.pending"))).toBeTruthy();
    expect(screen.getByText(t("institution.pendingHint"))).toBeTruthy();
    expect(screen.getByText(t("institution.noDomain"))).toBeTruthy();
  });

  it("shows the assigned domain once the institution is active", () => {
    renderWith({
      ...base,
      institution: { id: "i1", name: "200-maktab", provider: "kundalik", status: "active", domain: "200maktab.acnet.uz" },
    });

    expect(screen.getByText(t("institution.status.active"))).toBeTruthy();
    expect(screen.getByText("200maktab.acnet.uz")).toBeTruthy();
    expect(screen.queryByText(t("institution.pendingHint"))).toBeNull();
  });
});
