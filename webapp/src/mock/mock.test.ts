import { describe, expect, it } from "vitest";
import { ApiError } from "../api/client";
import { createMockApi, publicConfigFromBotconfig, scenarioFromSearch, type MockScenario } from "./index";
import { initialState } from "./fixtures";
import botconfig from "../../../config/botconfig.json";

const config = publicConfigFromBotconfig();
const api = (scenario: MockScenario = "active") =>
  createMockApi({ config, scenario, latencyMs: 0 });

describe("mock config", () => {
  it("takes the brand from botconfig.json", async () => {
    const got = await api().getConfig();
    expect(got.brand.name).toBe(botconfig.brand.name);
    expect(got.brand.root_domain).toBe(botconfig.brand.root_domain);
  });

  it("serves a legal document that names the brand", async () => {
    const doc = await api().getLegal("tos", "en");
    expect(doc.markdown).toContain(botconfig.brand.name);
  });
});

describe("scenarioFromSearch", () => {
  it("reads a known scenario and falls back to active", () => {
    expect(scenarioFromSearch("?mock=pending")).toBe("pending");
    expect(scenarioFromSearch("?mock=bogus")).toBe("active");
    expect(scenarioFromSearch("")).toBe("active");
  });
});

describe("mock API rules", () => {
  it("rejects mailbox creation for an unverified user with 403", async () => {
    const client = api("unverified");
    await expect(client.createMailbox({ kind: "personal" })).rejects.toMatchObject({ status: 403 });
  });

  it("returns ApiError for a wrong password on verify", async () => {
    const client = api("unverified");
    await expect(
      client.verify({ provider: "kundalik", login: "aziz", password: "wrong" }),
    ).rejects.toBeInstanceOf(ApiError);
  });

  it("marks the institution pending after a successful verify", async () => {
    const client = api("unverified");
    const me = await client.verify({ provider: "kundalik", login: "aziz", password: "secret" });
    expect(me.verified).toBe(true);
    expect(me.institution?.status).toBe("pending");
  });

  it("returns copies, so callers cannot change the store", async () => {
    const client = api("active");
    const first = await client.getMailboxes();
    first.length = 0;
    first.push({ ...first[0] ?? ({} as never), address: "tampered" });
    const second = await client.getMailboxes();
    expect(second.some((m) => m.address === "tampered")).toBe(false);
  });

  it("turns a foreign local part into a transfer", async () => {
    const client = api("active");
    const result = await client.createMailbox({ kind: "custom", local_part: "principal" });
    expect(result.transfer).toBeDefined();
    expect(result.mailbox).toBeUndefined();
  });

  it("creates a custom mailbox that waits for admin approval", async () => {
    const client = api("active");
    const result = await client.createMailbox({ kind: "custom", local_part: "robotics" });
    expect(result.mailbox?.status).toBe("pending_admin");
  });

  it("rejects too many outbound files with 422", async () => {
    const client = api("active");
    const mailbox = (await client.getMailboxes()).find((m) => m.status === "active");
    if (!mailbox) throw new Error("scenario has no active mailbox");
    const files = Array.from({ length: config.limits.outbound_max_files + 1 }, (_, i) => new File(["x"], `f${i}.txt`));
    await expect(
      client.sendOutbound({ mailbox_id: mailbox.id, to: "someone@example.org", subject: "", body: "", files }),
    ).rejects.toMatchObject({ status: 422 });
  });

  it("stores a sent letter as pending", async () => {
    const client = api("active");
    const mailbox = (await client.getMailboxes()).find((m) => m.status === "active");
    if (!mailbox) throw new Error("scenario has no active mailbox");
    const sent = await client.sendOutbound({
      mailbox_id: mailbox.id,
      to: "someone@example.org",
      subject: "Hello",
      body: "",
      files: [],
    });
    expect(sent.status).toBe("pending");
  });

  it("moves a domain from pending_dns to pending_admin on the second check", async () => {
    const client = api("active");
    const domain = (await client.getDomains())[0];
    expect(domain.status).toBe("pending_dns");
    await client.checkDomain(domain.id);
    const after = await client.checkDomain(domain.id);
    expect(after.status).toBe("pending_admin");
  });
});

describe("initialState", () => {
  it("leaves an unverified user with no institution data", () => {
    const state = initialState(config, "unverified", 0);
    expect(state.me.verified).toBe(false);
    expect(state.mailboxes).toHaveLength(0);
  });
});
