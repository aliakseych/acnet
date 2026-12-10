import { describe, expect, it } from "vitest";
import { addressPreview, validateCustomDomain, validateLocalPart } from "./domain";

const ROOT = "acnet.uz";

describe("validateCustomDomain", () => {
  it("accepts a plain registrable domain and normalizes case and whitespace", () => {
    expect(validateCustomDomain("  200Maktab.UZ ", ROOT)).toEqual({ ok: true, domain: "200maktab.uz" });
  });

  it("accepts subdomains", () => {
    expect(validateCustomDomain("school.edu.uz", ROOT)).toEqual({ ok: true, domain: "school.edu.uz" });
  });

  it("rejects empty input", () => {
    expect(validateCustomDomain("   ", ROOT)).toEqual({ ok: false, reason: "empty" });
  });

  it("rejects URLs and paths instead of bare domains", () => {
    expect(validateCustomDomain("https://school.uz", ROOT)).toEqual({ ok: false, reason: "invalid" });
    expect(validateCustomDomain("school.uz/mail", ROOT)).toEqual({ ok: false, reason: "invalid" });
  });

  it("rejects single-label names", () => {
    expect(validateCustomDomain("localhost", ROOT)).toEqual({ ok: false, reason: "invalid" });
  });

  it("rejects labels with leading or trailing hyphens and illegal characters", () => {
    expect(validateCustomDomain("-bad.uz", ROOT)).toEqual({ ok: false, reason: "invalid" });
    expect(validateCustomDomain("bad_name.uz", ROOT)).toEqual({ ok: false, reason: "invalid" });
    expect(validateCustomDomain("bad..uz", ROOT)).toEqual({ ok: false, reason: "invalid" });
  });

  it("rejects a TLD that is not alphabetic", () => {
    expect(validateCustomDomain("school.123", ROOT)).toEqual({ ok: false, reason: "invalid" });
  });

  it("rejects names under the brand root domain, which are issued by slug instead", () => {
    expect(validateCustomDomain("200maktab.acnet.uz", ROOT)).toEqual({ ok: false, reason: "brand_domain" });
    expect(validateCustomDomain("acnet.uz", ROOT)).toEqual({ ok: false, reason: "brand_domain" });
  });

  it("rejects overlong names", () => {
    const long = `${"a".repeat(63)}.${"b".repeat(63)}.${"c".repeat(63)}.${"d".repeat(63)}.uz`;
    expect(validateCustomDomain(long, ROOT)).toEqual({ ok: false, reason: "too_long" });
  });
});

describe("validateLocalPart", () => {
  it("accepts lowercase local parts with dots, dashes and underscores", () => {
    expect(validateLocalPart("Counselor.Ann-1")).toEqual({ ok: true, localPart: "counselor.ann-1" });
  });

  it("rejects empty values and leading or trailing dots", () => {
    expect(validateLocalPart("")).toEqual({ ok: false, reason: "empty" });
    expect(validateLocalPart(".ann")).toEqual({ ok: false, reason: "invalid" });
    expect(validateLocalPart("ann.")).toEqual({ ok: false, reason: "invalid" });
  });

  it("rejects characters outside the mailbox alphabet", () => {
    expect(validateLocalPart("ann@x")).toEqual({ ok: false, reason: "invalid" });
    expect(validateLocalPart("ан")).toEqual({ ok: false, reason: "invalid" });
  });
});

describe("addressPreview", () => {
  it("joins local part and domain", () => {
    expect(addressPreview("counselor", "200maktab.acnet.uz")).toBe("counselor@200maktab.acnet.uz");
  });

  it("returns null while the local part is empty", () => {
    expect(addressPreview("", "200maktab.acnet.uz")).toBeNull();
  });
});
