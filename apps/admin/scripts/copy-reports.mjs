// Copies the latest evaluation reports into ./data so they deploy with the app (Vercel, Docker).
import { cpSync, existsSync, mkdirSync, readdirSync } from "fs";
import path from "path";
const src = path.resolve(process.cwd(), "../../reports");
const dst = path.resolve(process.cwd(), "data");
mkdirSync(dst, { recursive: true });
if (existsSync(src)) {
  for (const f of readdirSync(src).filter((f) => f.startsWith("evaluation_") && f.endsWith(".json"))) {
    cpSync(path.join(src, f), path.join(dst, f));
    console.log("copied", f);
  }
} else console.log("no ../../reports directory; using committed ./data");
