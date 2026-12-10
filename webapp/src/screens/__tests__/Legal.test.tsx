// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import Legal from "../Legal";
import { config, makeApi, me, t } from "./fixtures";

afterEach(cleanup);

describe("Legal screen", () => {
  it("loads the document in the user's locale and renders headings and lists as text", async () => {
    const api = makeApi({
      getLegal: async (doc: string, lang: string) => ({
        lang,
        markdown: `# Terms of service\n\n## Use\n\n- Education only.\n\nPlain paragraph.`,
      }),
    });
    render(<Legal api={api} t={t} config={config} me={me} doc="tos" />);

    expect(await screen.findByRole("heading", { level: 1, name: "Terms of service" })).toBeTruthy();
    expect(screen.getByRole("heading", { level: 2, name: "Use" })).toBeTruthy();
    expect(screen.getByText("Education only.")).toBeTruthy();
    expect(screen.getByText("Plain paragraph.")).toBeTruthy();
    expect(api.getLegal).toHaveBeenCalledWith("tos", "en");
  });

  it("renders markup as text, never as HTML", async () => {
    const api = makeApi({
      getLegal: async (_doc: string, lang: string) => ({ lang, markdown: "<img src=x onerror=alert(1)>" }),
    });
    const { container } = render(<Legal api={api} t={t} config={config} me={me} doc="privacy" />);

    expect(await screen.findByText("<img src=x onerror=alert(1)>")).toBeTruthy();
    expect(container.querySelector("img")).toBeNull();
  });

  it("shows the load error when the document cannot be fetched", async () => {
    const api = makeApi({ getLegal: async () => Promise.reject(new TypeError("offline")) });
    render(<Legal api={api} t={t} config={config} me={me} doc="privacy" />);

    expect(await screen.findByText(t("legal.loadError"))).toBeTruthy();
  });
});
