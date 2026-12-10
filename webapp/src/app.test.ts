import { describe, expect, it } from "vitest";
import { resolveRoute } from "./app";

describe("resolveRoute", () => {
  it("sends unverified users to onboarding from every app route", () => {
    expect(resolveRoute("#/mailboxes", false)).toEqual({ name: "onboarding" });
    expect(resolveRoute("", false)).toEqual({ name: "onboarding" });
    expect(resolveRoute("#/outbox", false)).toEqual({ name: "onboarding" });
  });

  it("keeps the legal documents open before verification", () => {
    expect(resolveRoute("#/legal/tos", false)).toEqual({ name: "legal", doc: "tos" });
    expect(resolveRoute("#/legal/privacy", false)).toEqual({ name: "legal", doc: "privacy" });
  });

  it("opens the tab screens for verified users, with mailboxes as the default", () => {
    expect(resolveRoute("", true)).toEqual({ name: "mailboxes" });
    expect(resolveRoute("#/compose", true)).toEqual({ name: "compose" });
    expect(resolveRoute("#/transfers", true)).toEqual({ name: "transfers" });
    expect(resolveRoute("#/profile", true)).toEqual({ name: "profile" });
  });

  it("opens the secondary screens for verified users", () => {
    expect(resolveRoute("#/institution", true)).toEqual({ name: "institution" });
    expect(resolveRoute("#/outbox", true)).toEqual({ name: "outbox" });
    expect(resolveRoute("#/domains", true)).toEqual({ name: "domains" });
    expect(resolveRoute("#/onboarding", true)).toEqual({ name: "onboarding" });
  });

  it("falls back to mailboxes for unknown paths and unknown legal docs", () => {
    expect(resolveRoute("#/nope", true)).toEqual({ name: "mailboxes" });
    expect(resolveRoute("#/legal/other", true)).toEqual({ name: "mailboxes" });
  });
});
