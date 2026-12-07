// Build-time asset staging (runs as `prebuild`):
// 1. latest evaluation reports -> ./data (dashboard)
// 2. Tesseract.js worker, wasm core and heb/eng language data -> ./public/tesseract (self-hosted on-device OCR)
import { cpSync, existsSync, mkdirSync, readdirSync } from "fs";
import path from "path";

const root = process.cwd();
const src = path.resolve(root, "../../reports");
const dst = path.resolve(root, "data");
mkdirSync(dst, { recursive: true });
if (existsSync(src)) {
  for (const f of readdirSync(src).filter((f) => f.startsWith("evaluation_") && f.endsWith(".json"))) {
    cpSync(path.join(src, f), path.join(dst, f));
    console.log("copied report", f);
  }
}

const t = path.join(root, "public/tesseract");
mkdirSync(path.join(t, "core"), { recursive: true });
mkdirSync(path.join(t, "lang"), { recursive: true });
cpSync(path.join(root, "node_modules/tesseract.js/dist/worker.min.js"), path.join(t, "worker.min.js"));
const core = path.join(root, "node_modules/tesseract.js-core");
for (const f of readdirSync(core).filter((f) => /^tesseract-core.*lstm\.(wasm\.js|js|wasm)$/.test(f))) cpSync(path.join(core, f), path.join(t, "core", f));
for (const lang of ["heb", "eng"]) {
  cpSync(path.join(root, `node_modules/@tesseract.js-data/${lang}/4.0.0_best_int/${lang}.traineddata.gz`), path.join(t, "lang", `${lang}.traineddata.gz`));
}
console.log("staged tesseract assets");
