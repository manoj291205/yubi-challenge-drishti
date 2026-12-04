import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { fileURLToPath } from "node:url";

export default defineConfig({
  base: "/",
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@fixtures": fileURLToPath(new URL("../../contracts/fixtures", import.meta.url)) } },
  server: {
    host: "127.0.0.1",
    proxy: { "/v1": "http://localhost:8000" },
  },
});
