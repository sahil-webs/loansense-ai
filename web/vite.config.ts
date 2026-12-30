import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const API = ["applications", "auth", "chat", "emi-check", "fields", "policy", "risk-demo", "users"];

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // While developing, `npm run dev` passes API calls on to the Python server.
  server: { proxy: Object.fromEntries(API.map((path) => [`/${path}`, "http://127.0.0.1:8000"])) },
});
