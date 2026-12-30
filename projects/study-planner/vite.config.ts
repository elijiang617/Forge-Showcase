import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

// A page opened with a double click may not load modules. One plain script works there and on a server.
const plainScript: Plugin = {
  name: "plain-script",
  enforce: "post",
  transformIndexHtml: (html) => html.replace(/<script type="module" crossorigin/g, "<script defer").replace(/ crossorigin/g, ""),
};

export default defineConfig({
  base: "./",
  plugins: [react(), plainScript],
  build: { modulePreload: false, rollupOptions: { output: { format: "iife", entryFileNames: "planner.js", assetFileNames: "planner[extname]" } } },
});
