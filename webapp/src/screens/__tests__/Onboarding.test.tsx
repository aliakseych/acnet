// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/api/client";
import type { Me } from "@/api/types";
import Onboarding from "../Onboarding";
import { config, makeApi, t, type MockApi } from "./fixtures";

afterEach(cleanup);

const unverified: Me = { id: "u1", telegram_id: 42, locale: "en", verified: false };
const verified: Me = {
  ...unverified,
  verified: true,
  provider: "kundalik",
  original_name: { first: "Aziz", last: "Karimov" },
  display_name: { first: "Aziz", last: "Karimov" },
  institution: { id: "i1", name: "200-maktab", provider: "kundalik", status: "pending" },
};

function renderScreen(api: MockApi, onMeChange = vi.fn()) {
  return render(<Onboarding api={api} t={t} config={config} me={unverified} onMeChange={onMeChange} />);
}

function providersApi() {
  return makeApi({
    getProviders: async () => [
      { id: "emis", title: "EMIS" },
      { id: "kundalik", title: "Kundalik" },
      { id: "hemis", title: "HEMIS" },
    ],
  });
}

describe("Onboarding screen", () => {
  it("lists providers from the API and verifies the chosen one", async () => {
    const api = providersApi();
    api.verify.mockResolvedValue(verified);
    const onMeChange = vi.fn();
    renderScreen(api, onMeChange);

    fireEvent.change(await screen.findByLabelText(t("onboarding.provider")), { target: { value: "kundalik" } });
    fireEvent.change(screen.getByLabelText(t("onboarding.login")), { target: { value: "aziz.k" } });
    fireEvent.change(screen.getByLabelText(t("onboarding.password")), { target: { value: "secret" } });
    fireEvent.click(screen.getByRole("button", { name: t("onboarding.submit") }));

    await waitFor(() => expect(onMeChange).toHaveBeenCalledWith(verified));
    expect(api.verify).toHaveBeenCalledWith({ provider: "kundalik", login: "aziz.k", password: "secret" });
  });

  it("requires the HEMIS university before calling the API", async () => {
    const api = providersApi();
    renderScreen(api);

    fireEvent.change(await screen.findByLabelText(t("onboarding.provider")), { target: { value: "hemis" } });
    fireEvent.change(screen.getByLabelText(t("onboarding.login")), { target: { value: "s1" } });
    fireEvent.change(screen.getByLabelText(t("onboarding.password")), { target: { value: "p" } });
    fireEvent.click(screen.getByRole("button", { name: t("onboarding.submit") }));

    expect(await screen.findByLabelText(t("onboarding.hemisUniversity"))).toBeTruthy();
    expect(api.verify).not.toHaveBeenCalled();
  });

  it("shows the localized message for wrong credentials", async () => {
    const api = providersApi();
    api.verify.mockRejectedValue(new ApiError(422, "invalid_credentials", "bad"));
    renderScreen(api);

    fireEvent.change(await screen.findByLabelText(t("onboarding.login")), { target: { value: "x" } });
    fireEvent.change(screen.getByLabelText(t("onboarding.password")), { target: { value: "y" } });
    fireEvent.click(screen.getByRole("button", { name: t("onboarding.submit") }));

    expect(await screen.findByText(t("errors.invalid_credentials"))).toBeTruthy();
  });

  it("links the accepted documents to the legal routes", async () => {
    renderScreen(providersApi());
    await screen.findByLabelText(t("onboarding.provider"));

    expect(screen.getByRole("link", { name: t("legal.tos") }).getAttribute("href")).toBe("#/legal/tos");
    expect(screen.getByRole("link", { name: t("legal.privacy") }).getAttribute("href")).toBe("#/legal/privacy");
  });
});
