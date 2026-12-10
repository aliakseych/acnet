// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { Transfer } from "@/api/types";
import Transfers from "../Transfers";
import { config, makeApi, me, t, type MockApi } from "./fixtures";

afterEach(cleanup);

const incoming: Transfer = {
  id: "t1",
  address: "counselor@200maktab.acnet.uz",
  from_user_name: "Vali",
  to_user_name: "Ali",
  message: "Please hand it over",
  owner_decision: "pending",
  admin_decision: "pending",
  status: "pending",
  direction: "incoming",
};

const outgoing: Transfer = {
  ...incoming,
  id: "t2",
  address: "ali.karimov@200maktab.acnet.uz",
  from_user_name: "Ali",
  to_user_name: "Dilnoza",
  message: undefined,
  owner_decision: "accepted",
  admin_decision: "pending",
  direction: "outgoing",
};

function renderScreen(api: MockApi) {
  return render(<Transfers api={api} t={t} config={config} me={me} />);
}

describe("Transfers screen", () => {
  it("shows incoming requests with accept and decline actions", async () => {
    const api = makeApi({ getTransfers: async () => [incoming] });
    renderScreen(api);

    expect(await screen.findByText("counselor@200maktab.acnet.uz")).toBeTruthy();
    expect(screen.getByText("Please hand it over")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Accept" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Decline" })).toBeTruthy();
  });

  it("accepts an incoming request and confirms it", async () => {
    const api = makeApi({
      getTransfers: async () => [incoming],
      respondTransfer: async () => ({ ...incoming, owner_decision: "accepted" }),
    });
    renderScreen(api);

    fireEvent.click(await screen.findByRole("button", { name: "Accept" }));

    expect(api.respondTransfer).toHaveBeenCalledWith("t1", true);
    expect(await screen.findByText("Transfer accepted. An administrator will confirm it.")).toBeTruthy();
  });

  it("declines an incoming request", async () => {
    const api = makeApi({
      getTransfers: async () => [incoming],
      respondTransfer: async () => ({ ...incoming, owner_decision: "declined", status: "denied" }),
    });
    renderScreen(api);

    fireEvent.click(await screen.findByRole("button", { name: "Decline" }));

    expect(api.respondTransfer).toHaveBeenCalledWith("t1", false);
    expect(await screen.findByText("Transfer declined.")).toBeTruthy();
  });

  it("shows outgoing requests with their current stage", async () => {
    const api = makeApi({ getTransfers: async () => [outgoing] });
    renderScreen(api);

    expect(await screen.findByText("Owner accepted")).toBeTruthy();
    expect(screen.getByText("Waiting for administrator")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Accept" })).toBeNull();
  });
});
