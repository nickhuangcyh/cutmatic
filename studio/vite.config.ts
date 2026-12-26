import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The built page ships inside the skill, so people who install it need no Node.js.
export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "../skills/media/video-studio/assets/app",
    emptyOutDir: true,
    target: "chrome120",
    rollupOptions: {
      output: { entryFileNames: "app.js", assetFileNames: "app[extname]", codeSplitting: false },
    },
  },
});
