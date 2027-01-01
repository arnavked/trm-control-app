import { defineConfig } from "vite";

export default defineConfig({
  oxc: { jsx: { runtime: "automatic" } },
  build: { chunkSizeWarningLimit: 1500 }, // Plotly alone is 1.2 MB
  server: {
    port: 5180, // not the usual 5173, which other projects often use
    strictPort: true, // stop with an error if the port is taken, instead of moving to another one
    // The page asks for /api/..., and Vite passes that on to the backend (uvicorn).
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
