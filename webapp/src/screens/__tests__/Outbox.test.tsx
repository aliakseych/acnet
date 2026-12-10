// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { Outbound } from "@/api/types";
import Outbox from "../Outbox";
import { config, makeApi, me, t, type MockApi } from "./fixtures";

afterEach(cleanup);

const sent: Outbound = {
  id: "o1",
  mailbox_address: "ali.karimov@200maktab.acnet.uz",
  to: "dean@uni.uz",
  subject: "Application",
  status: "sent",
  files: [{ name: "cv.pdf", size: 2048 }],
  created_at: "2026-12-10T08:00:00Z",
};

const denied: Outbound = { ...sent, id: "o2", subject: "Spam", status: "denied", files: [] };

function renderScreen(api: MockApi) {
  return render(<Outbox api={api} t={t} config={config} me={me} />);
}

describe("Outbox screen", () => {
  it("shows an empty state when nothing was sent", async () => {
    renderScreen(makeApi());

    expect(await screen.findByText("You have not sent any letters yet.")).toBeTruthy();
  });

  it("lists letters with their recipient, attachment count and status", async () => {
    renderScreen(makeApi({ getOutbound: async () => [sent, denied] }));

    expect(await screen.findByText("Application")).toBeTruthy();
    expect(screen.getAllByText("To dean@uni.uz")).toHaveLength(2);
    expect(screen.getByText("1 attachments")).toBeTruthy();
    expect(screen.getAllByText("Sent").length).toBeGreaterThan(0);
    expect(screen.getByText("Denied")).toBeTruthy();
  });
});
