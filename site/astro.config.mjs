import react from "@astrojs/react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "astro/config";
import botconfig from "../config/botconfig.json" with { type: "json" };

export default defineConfig({
  site: botconfig.brand.site_url,
  output: "static",
  integrations: [react()],
  vite: {
    plugins: [tailwindcss()],
  },
});
