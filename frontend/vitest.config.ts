import react from "@vitejs/plugin-react";
import path from "path";
import { defineConfig } from "vitest/config";

// Vitest config for component tests (TODO step 7).
// Run with: npm test   (from frontend/)
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      // Match the "@/*" path alias in tsconfig.json.
      "@": path.resolve(__dirname, "."),
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./tests/setup.ts"],
    include: ["tests/**/*.test.{ts,tsx}"],
  },
});
