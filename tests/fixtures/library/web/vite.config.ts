import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  base: "/app/",
  plugins: [react()],
  build: { outDir: "dist" },
  test: {
    environment: "jsdom",
    include: ["src/layer-tests/**/*.test.ts?(x)"],
  },
});
