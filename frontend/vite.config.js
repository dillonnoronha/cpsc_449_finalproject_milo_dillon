import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Vite settings: `npm run dev` serves on port 5173 for local work,
// and `npm start` (vite preview) serves the built site on $PORT for Railway.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173 },
  preview: {
    host: "0.0.0.0",
    port: Number(process.env.PORT) || 4173,
    allowedHosts: true,
  },
});
