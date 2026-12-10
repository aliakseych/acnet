// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { Mailbox } from "@/api/types";
import type { OutboundInput } from "@/api/client";
import Compose from "../Compose";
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

const pending: Mailbox = { ...active, id: "m2", address: "counselor@200maktab.acnet.uz", status: "pending_admin" };

function renderScreen(api: MockApi) {
  return render(<Compose api={api} t={t} config={config} me={me} />);
}

function fileInput(container: HTMLElement) {
  return container.querySelector('input[type="file"]') as HTMLInputElement;
}

function makeFiles(count: number, size = 1024): File[] {
  return Array.from({ length: count }, (_, i) => new File([new Uint8Array(size)], `doc${i}.pdf`, { type: "application/pdf" }));
}

describe("Compose screen", () => {
  it("offers only active mailboxes as sender", async () => {
    const api = makeApi({ getMailboxes: async () => [active, pending] });
    renderScreen(api);

    const from = await screen.findByLabelText("From");
    const options = Array.from((from as HTMLSelectElement).options).map((o) => o.value);
    expect(options).toEqual(["m1"]);
  });

  it("explains when no mailbox is active", async () => {
    const api = makeApi({ getMailboxes: async () => [pending] });
    renderScreen(api);

    expect(await screen.findByText("Create an active mailbox first.")).toBeTruthy();
  });

  it("rejects an invalid recipient without sending", async () => {
    const api = makeApi({ getMailboxes: async () => [active] });
    renderScreen(api);

    fireEvent.change(await screen.findByLabelText("To"), { target: { value: "not-an-email" } });
    fireEvent.click(screen.getByRole("button", { name: "Send for approval" }));

    expect(await screen.findByText("Enter a valid email address.")).toBeTruthy();
    expect(api.sendOutbound).not.toHaveBeenCalled();
  });

  it("refuses more files than the configured limit", async () => {
    const api = makeApi({ getMailboxes: async () => [active] });
    const { container } = renderScreen(api);
    await screen.findByLabelText("From");

    fireEvent.change(fileInput(container), { target: { files: makeFiles(config.limits.outbound_max_files + 1) } });

    expect(await screen.findByText(`You can attach up to ${config.limits.outbound_max_files} files.`)).toBeTruthy();
  });

  it("sends a multipart form with mailbox, recipient, subject, body and files", async () => {
    const api = makeApi({
      getMailboxes: async () => [active],
      sendOutbound: async () => ({
        id: "o1",
        mailbox_address: active.address,
        to: "dean@uni.uz",
        subject: "Hello",
        status: "pending",
        files: [],
        created_at: "2026-12-10T00:00:00Z",
      }),
    });
    const { container } = renderScreen(api);
    await screen.findByLabelText("From");

    fireEvent.change(screen.getByLabelText("To"), { target: { value: "dean@uni.uz" } });
    fireEvent.change(screen.getByLabelText("Subject"), { target: { value: "Hello" } });
    fireEvent.change(screen.getByLabelText("Message"), { target: { value: "Body text" } });
    fireEvent.change(fileInput(container), { target: { files: makeFiles(2) } });
    fireEvent.click(screen.getByRole("button", { name: "Send for approval" }));

    await waitFor(() => expect(api.sendOutbound).toHaveBeenCalledTimes(1));
    const input = api.sendOutbound.mock.calls[0][0] as OutboundInput;
    expect(input.mailbox_id).toBe("m1");
    expect(input.to).toBe("dean@uni.uz");
    expect(input.subject).toBe("Hello");
    expect(input.body).toBe("Body text");
    expect(input.files).toHaveLength(2);
    expect(await screen.findByText("Sent for approval.")).toBeTruthy();
  });
});
