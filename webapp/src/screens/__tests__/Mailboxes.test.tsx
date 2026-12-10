// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { ApiError } from "@/api/client";
import type { Mailbox, Transfer } from "@/api/types";
import Mailboxes from "../Mailboxes";
import { config, makeApi, me, t, type MockApi } from "./fixtures";

afterEach(cleanup);

const active: Mailbox = {
  id: "m1",
  address: "ali.karimov@200maktab.acnet.uz",
  local_part: "ali.karimov",
  domain: "200maktab.acnet.uz",
  kind: "personal",
  status: "active",
};

const transferResult: Transfer = {
  id: "t1",
  address: "counselor@200maktab.acnet.uz",
  from_user_name: "Ali",
  to_user_name: "Vali",
  message: "I am the new counselor",
  owner_decision: "pending",
  admin_decision: "pending",
  status: "pending",
  direction: "outgoing",
};

function renderScreen(api: MockApi) {
  return render(<Mailboxes api={api} t={t} config={config} me={me} />);
}

describe("Mailboxes screen", () => {
  it("lists mailboxes with their localized status", async () => {
    const api = makeApi({ getMailboxes: async () => [active] });
    renderScreen(api);

    expect(await screen.findByText(active.address)).toBeTruthy();
    expect(screen.getByText("Active")).toBeTruthy();
  });

  it("shows the live address preview built from the institution domain", async () => {
    const api = makeApi();
    renderScreen(api);

    fireEvent.click(await screen.findByRole("button", { name: "New mailbox" }));
    fireEvent.click(screen.getByRole("radio", { name: /Custom/ }));
    fireEvent.change(screen.getByLabelText("Address before @"), { target: { value: "Counselor" } });

    expect(screen.getByText("Address: counselor@200maktab.acnet.uz")).toBeTruthy();
  });

  it("does not submit an invalid local part", async () => {
    const api = makeApi();
    renderScreen(api);

    fireEvent.click(await screen.findByRole("button", { name: "New mailbox" }));
    fireEvent.click(screen.getByRole("radio", { name: /Custom/ }));
    fireEvent.change(screen.getByLabelText("Address before @"), { target: { value: "bad name!" } });
    fireEvent.click(screen.getByRole("button", { name: "Create" }));

    expect(await screen.findByText("Use lowercase letters, digits, dots, dashes or underscores.")).toBeTruthy();
    expect(api.createMailbox).not.toHaveBeenCalled();
  });

  it("creates a custom mailbox and reloads the list", async () => {
    const created: Mailbox = { ...active, id: "m2", address: "counselor@200maktab.acnet.uz", local_part: "counselor", kind: "custom", status: "pending_admin" };
    const api = makeApi({
      createMailbox: async () => ({ mailbox: created }),
    });
    renderScreen(api);

    fireEvent.click(await screen.findByRole("button", { name: "New mailbox" }));
    fireEvent.click(screen.getByRole("radio", { name: /Custom/ }));
    fireEvent.change(screen.getByLabelText("Address before @"), { target: { value: "counselor" } });
    fireEvent.click(screen.getByRole("button", { name: "Create" }));

    expect(await screen.findByText("Mailbox created.")).toBeTruthy();
    expect(api.createMailbox).toHaveBeenCalledWith({ kind: "custom", local_part: "counselor" });
    expect(api.getMailboxes).toHaveBeenCalledTimes(2);
  });

  it("offers a transfer request with a message when the address is taken", async () => {
    const api = makeApi({
      createMailbox: async (body: { message?: string }) => {
        if (!body.message) throw new ApiError(409, "conflict", "taken");
        return { transfer: transferResult };
      },
    });
    renderScreen(api);

    fireEvent.click(await screen.findByRole("button", { name: "New mailbox" }));
    fireEvent.click(screen.getByRole("radio", { name: /Custom/ }));
    fireEvent.change(screen.getByLabelText("Address before @"), { target: { value: "counselor" } });
    fireEvent.click(screen.getByRole("button", { name: "Create" }));

    expect(await screen.findByText("This address already belongs to someone. You can send a transfer request instead.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Message to the current owner"), { target: { value: "I am the new counselor" } });
    fireEvent.click(screen.getByRole("button", { name: "Send transfer request" }));

    await waitFor(() =>
      expect(api.createMailbox).toHaveBeenLastCalledWith({ kind: "custom", local_part: "counselor", message: "I am the new counselor" }),
    );
    expect(await screen.findByText("Transfer request sent. The current owner and an administrator will decide.")).toBeTruthy();
  });
});
