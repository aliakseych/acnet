import { describe, expect, it } from "vitest";
import { ApiError, createApiClient } from "./client";

type Call = { url: string; init: RequestInit };

function fakeFetch(responses: Array<{ status: number; body?: unknown }>) {
  const calls: Call[] = [];
  const impl = async (input: RequestInfo | URL, init: RequestInit = {}) => {
    calls.push({ url: String(input), init });
    const next = responses.shift();
    if (!next) throw new Error("unexpected extra request");
    if (next.status === 204) return new Response(null, { status: 204 });
    return new Response(JSON.stringify(next.body ?? {}), {
      status: next.status,
      headers: { "content-type": "application/json" },
    });
  };
  return { calls, fetch: impl as typeof fetch };
}

const client = (fetchImpl: typeof fetch, initData = "auth_date=1&hash=abc") =>
  createApiClient({ baseUrl: "/api/v1", getInitData: () => initData, fetch: fetchImpl });

describe("api client", () => {
  it("sends the tma authorization header on authenticated calls", async () => {
    const f = fakeFetch([{ status: 200, body: [] }]);
    await client(f.fetch).getMailboxes();
    expect(f.calls[0].url).toBe("/api/v1/mailboxes");
    expect((f.calls[0].init.headers as Record<string, string>).Authorization).toBe("tma auth_date=1&hash=abc");
  });

  it("does not send an authorization header on public endpoints", async () => {
    const f = fakeFetch([{ status: 200, body: { lang: "ru", markdown: "# x" } }]);
    const legal = await client(f.fetch).getLegal("tos", "ru");
    expect(f.calls[0].url).toBe("/api/v1/legal/tos?lang=ru");
    expect((f.calls[0].init.headers as Record<string, string> | undefined)?.Authorization).toBeUndefined();
    expect(legal.markdown).toBe("# x");
  });

  it("posts mailbox creation as JSON", async () => {
    const f = fakeFetch([{ status: 200, body: { mailbox: { id: "m1" } } }]);
    await client(f.fetch).createMailbox({ kind: "custom", local_part: "counselor", message: "hi" });
    expect(f.calls[0].init.method).toBe("POST");
    expect(JSON.parse(String(f.calls[0].init.body))).toEqual({ kind: "custom", local_part: "counselor", message: "hi" });
    expect((f.calls[0].init.headers as Record<string, string>)["Content-Type"]).toBe("application/json");
  });

  it("sends outbound mail as multipart without forcing a content type", async () => {
    const f = fakeFetch([{ status: 200, body: { id: "o1" } }]);
    await client(f.fetch).sendOutbound({ mailbox_id: "m1", to: "a@b.uz", subject: "s", body: "x", files: [] });
    expect(f.calls[0].url).toBe("/api/v1/outbound");
    expect(f.calls[0].init.body).toBeInstanceOf(FormData);
    expect((f.calls[0].init.headers as Record<string, string>)["Content-Type"]).toBeUndefined();
  });

  it("appends text fields before file parts in outbound multipart", async () => {
    const f = fakeFetch([{ status: 200, body: { id: "o1" } }]);
    const files = [new File(["a"], "a.pdf"), new File(["b"], "b.pdf")];
    await client(f.fetch).sendOutbound({ mailbox_id: "m1", to: "a@b.uz", subject: "s", body: "x", files });
    const body = f.calls[0].init.body as FormData;
    expect([...body.keys()]).toEqual(["mailbox_id", "to", "subject", "body", "files", "files"]);
    expect(body.get("to")).toBe("a@b.uz");
    expect((body.getAll("files") as File[]).map((f) => f.name)).toEqual(["a.pdf", "b.pdf"]);
  });

  it("returns undefined for 204 responses", async () => {
    const f = fakeFetch([{ status: 204 }]);
    await expect(client(f.fetch).deleteMailbox("m1")).resolves.toBeUndefined();
    expect(f.calls[0].init.method).toBe("DELETE");
  });

  it("raises ApiError carrying the contract error code", async () => {
    const f = fakeFetch([{ status: 409, body: { error: { code: "conflict", message: "taken" } } }]);
    const err = await client(f.fetch).createMailbox({ kind: "personal" }).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 409, code: "conflict", message: "taken" });
  });

  it("falls back to a generic error when the body is not the contract shape", async () => {
    const f = fakeFetch([{ status: 500, body: "boom" }]);
    const err = (await client(f.fetch).getMe().catch((e: unknown) => e)) as ApiError;
    expect(err.status).toBe(500);
    expect(err.code).toBe("http_error");
  });

  it("encodes path ids and transfer decisions", async () => {
    const f = fakeFetch([{ status: 200, body: {} }]);
    await client(f.fetch).respondTransfer("t/1", true);
    expect(f.calls[0].url).toBe("/api/v1/transfers/t%2F1/respond");
    expect(JSON.parse(String(f.calls[0].init.body))).toEqual({ accept: true });
  });
});
