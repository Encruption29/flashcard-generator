import { defineConfig } from "vite";
import tailwindcss from "@tailwindcss/vite";

/*
  CSP produksi — HARUS sama dengan header di vercel.json dan
  scripts/web_server.py (kecuali frame-ancestors yang diabaikan bila lewat
  <meta>). Disuntik sebagai <meta> saat build; dev server sengaja bebas CSP
  agar HMR Vite bisa jalan.
*/
const CSP =
  "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'";

export default defineConfig({
  build: {
    // Jangan inline font kecil sebagai data: URI — CSP font-src tetap 'self'.
    assetsInlineLimit: 0,
  },
  plugins: [
    tailwindcss(),
    {
      name: "inject-csp-meta",
      apply: "build",
      transformIndexHtml() {
        return [
          {
            tag: "meta",
            attrs: { "http-equiv": "Content-Security-Policy", content: CSP },
            injectTo: "head-prepend",
          },
        ];
      },
    },
  ],
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8788",
    },
  },
});
