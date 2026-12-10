import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { readFileSync } from "node:fs";
import { defineConfig } from "vite";

const botconfig = JSON.parse(readFileSync(new URL("../config/botconfig.json", import.meta.url), "utf8"));

const src = fileURLToPath(new URL("./src", import.meta.url));

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    { name: "brand-title", transformIndexHtml: (html) => html.replace(/<title>.*<\/title>/, `<title>${botconfig.brand.name}</title>`) },
  ],
  resolve: { alias: [{ find: /^@\/(.*)$/, replacement: `${src}/$1` }] },
  server: { port: 3000 },
});
