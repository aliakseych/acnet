// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { CustomDomain } from "@/api/types";
import Domains from "../Domains";
import { config, makeApi, me, t, type MockApi } from "./fixtures";

afterEach(cleanup);

const pendingDns: CustomDomain = {
  id: "d1",
  domain: "school.edu.uz",
  scope: "institution",
  status: "pending_dns",
  records: [
    { type: "MX", name: "school.edu.uz", value: "10 mx.acnet.uz" },
    { type: "TXT", name: "_acnet.school.edu.uz", value: "acnet-verify=abc123" },
  ],
};

function renderScreen(api: MockApi) {
  return render(<Domains api={api} t={t} config={config} me={me} />);
}

describe("Domains screen", () => {
  it("rejects an invalid domain on the client and does not call the API", async () => {
    const api = makeApi();
    renderScreen(api);

    fireEvent.change(await screen.findByLabelText("Domain"), { target: { value: "https://school.uz/mail" } });
    fireEvent.click(screen.getByRole("button", { name: "Add domain" }));

    expect(await screen.findByText("Enter a bare domain like school.edu.uz, without http:// or a path.")).toBeTruthy();
    expect(api.addDomain).not.toHaveBeenCalled();
  });

  it("rejects domains under the brand root", async () => {
    const api = makeApi();
    renderScreen(api);

    fireEvent.change(await screen.findByLabelText("Domain"), { target: { value: "200maktab.acnet.uz" } });
    fireEvent.click(screen.getByRole("button", { name: "Add domain" }));

    expect(await screen.findByText("Subdomains of acnet.uz are issued automatically. Choose your own domain.")).toBeTruthy();
    expect(api.addDomain).not.toHaveBeenCalled();
  });

  it("adds a domain with the chosen scope and shows MX and TXT records with instructions", async () => {
    const api = makeApi({ addDomain: async () => pendingDns });
    renderScreen(api);

    fireEvent.change(await screen.findByLabelText("Domain"), { target: { value: "School.edu.uz" } });
    fireEvent.change(screen.getByLabelText("Used for"), { target: { value: "personal" } });
    fireEvent.click(screen.getByRole("button", { name: "Add domain" }));

    await waitFor(() => expect(api.addDomain).toHaveBeenCalledWith({ domain: "school.edu.uz", scope: "personal" }));
    expect(await screen.findByText("acnet-verify=abc123")).toBeTruthy();
    expect(screen.getByText("10 mx.acnet.uz")).toBeTruthy();
    expect(screen.getByText("What to do")).toBeTruthy();
    expect(screen.getByText("Add an MX record for school.edu.uz with the value mx.acnet.uz and priority 10.")).toBeTruthy();
  });

  it("copies a record value to the clipboard", async () => {
    const writeText = vi.fn(async () => undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    const api = makeApi({ getDomains: async () => [pendingDns] });
    renderScreen(api);

    fireEvent.click((await screen.findAllByRole("button", { name: "Copy" }))[0]);

    await waitFor(() => expect(writeText).toHaveBeenCalledWith("10 mx.acnet.uz"));
  });

  it("re-checks DNS and reports that records are not visible yet", async () => {
    const api = makeApi({ getDomains: async () => [pendingDns], checkDomain: async () => pendingDns });
    renderScreen(api);

    fireEvent.click(await screen.findByRole("button", { name: "Check" }));

    expect(api.checkDomain).toHaveBeenCalledWith("d1");
    expect(await screen.findByText("Records are not visible yet. Try again later.")).toBeTruthy();
  });

  it("reports found records once the domain moves to admin review", async () => {
    const api = makeApi({
      getDomains: async () => [pendingDns],
      checkDomain: async () => ({ ...pendingDns, status: "pending_admin" as const }),
    });
    renderScreen(api);

    fireEvent.click(await screen.findByRole("button", { name: "Check" }));

    expect(await screen.findByText("Records found. Waiting for administrator approval.")).toBeTruthy();
  });
});
