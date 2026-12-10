// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Me } from "@/api/types";
import Profile from "../Profile";
import { config, makeApi, t, type MockApi } from "./fixtures";

afterEach(cleanup);

const me: Me = {
  id: "u1",
  telegram_id: 42,
  locale: "en",
  verified: true,
  provider: "kundalik",
  original_name: { first: "Aziz", last: "Karimov" },
  display_name: { first: "Aziz", last: "Karimov" },
  institution: { id: "i1", name: "200-maktab", provider: "kundalik", status: "active", domain: "200maktab.acnet.uz" },
};

function renderScreen(api: MockApi, onMeChange = vi.fn()) {
  render(<Profile api={api} t={t} config={config} me={me} onMeChange={onMeChange} />);
  return { onMeChange };
}

describe("Profile screen", () => {
  it("keeps the original name read-only", () => {
    renderScreen(makeApi());

    expect(screen.getByText("Aziz Karimov", { selector: "[data-original-name]" })).toBeTruthy();
    expect(screen.queryByLabelText(t("profile.originalName"))).toBeNull();
  });

  it("sends a changed display name and tells the user it awaits approval", async () => {
    const api = makeApi();
    const changed: Me = { ...me, display_name: { first: "Aziz", last: "Qarimov" } };
    api.patchMe.mockResolvedValue(changed);
    const { onMeChange } = renderScreen(api);

    fireEvent.change(screen.getByLabelText(t("profile.lastName")), { target: { value: "Qarimov" } });
    fireEvent.click(screen.getByRole("button", { name: t("profile.saveDisplayName") }));

    await waitFor(() => expect(onMeChange).toHaveBeenCalledWith(changed));
    expect(api.patchMe).toHaveBeenCalledWith({ display_name: { first: "Aziz", last: "Qarimov" } });
    expect(await screen.findByText(t("profile.pendingApproval"))).toBeTruthy();
  });

  it("changes the language through the API", async () => {
    const api = makeApi();
    const updated: Me = { ...me, locale: "ru" };
    api.patchMe.mockResolvedValue(updated);
    const { onMeChange } = renderScreen(api);

    fireEvent.change(screen.getByLabelText(t("profile.language")), { target: { value: "ru" } });

    await waitFor(() => expect(onMeChange).toHaveBeenCalledWith(updated));
    expect(api.patchMe).toHaveBeenCalledWith({ locale: "ru" });
  });

  it("offers the institution, sent and domains screens", () => {
    renderScreen(makeApi());

    expect(screen.getByRole("link", { name: t("institution.title") }).getAttribute("href")).toBe("#/institution");
    expect(screen.getByRole("link", { name: t("nav.outbound") }).getAttribute("href")).toBe("#/outbox");
    expect(screen.getByRole("link", { name: t("nav.domains") }).getAttribute("href")).toBe("#/domains");
  });
});
