import esbuild from "esbuild";
import { copyFileSync, mkdirSync } from "node:fs";

mkdirSync("dist", { recursive: true });
copyFileSync("src/popup/popup.html", "dist/popup.html");

await esbuild.build({
  entryPoints: {
    background: "src/background/index.ts",
    content: "src/content/index.ts",
    popup: "src/popup/popup.ts"
  },
  bundle: true,
  outdir: "dist",
  format: "esm",
  target: "chrome116",
  sourcemap: true
});
console.log("Browser extension built to dist/");
