// On-device OCR in the browser (Tesseract.js, Hebrew + English). Engine and language data are
// self-hosted under /tesseract (copied at build), so the photo never leaves the phone.

import { parseSignage, type OcrLine, type Parsed } from "./signage";

type Worker = Awaited<ReturnType<typeof import("tesseract.js")["createWorker"]>>;
let workerPromise: Promise<Worker> | null = null;

export function getWorker(onProgress?: (p: number) => void): Promise<Worker> {
  if (!workerPromise) {
    workerPromise = (async () => {
      const { createWorker, OEM, PSM } = await import("tesseract.js");
      const worker = await createWorker(["heb", "eng"], OEM.LSTM_ONLY, {
        workerPath: "/tesseract/worker.min.js",
        corePath: "/tesseract/core",
        langPath: "/tesseract/lang",
        workerBlobURL: false,
        gzip: true,
        logger: (m: { status: string; progress: number }) => {
          if (onProgress && m.status === "recognizing text") onProgress(m.progress);
        },
      });
      // Sparse-text mode: parking signs are a few large, scattered tokens (tested: reads "C124" where AUTO did not).
      await worker.setParameters({ tessedit_pageseg_mode: PSM.SPARSE_TEXT });
      return worker;
    })().catch((e) => { workerPromise = null; throw e; });
  }
  return workerPromise;
}

/** Downscale + greyscale + contrast: faster and usually more accurate on parking signs. */
export async function prepare(file: Blob, maxSide = 1600): Promise<{ canvas: HTMLCanvasElement; jpeg: Blob }> {
  const bmp = await createImageBitmap(file);
  const scale = Math.min(1, maxSide / Math.max(bmp.width, bmp.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bmp.width * scale);
  canvas.height = Math.round(bmp.height * scale);
  const ctx = canvas.getContext("2d")!;
  ctx.drawImage(bmp, 0, 0, canvas.width, canvas.height);
  const jpeg = await new Promise<Blob>((r) => canvas.toBlob((b) => r(b!), "image/jpeg", 0.72));
  const ocrCanvas = document.createElement("canvas");
  ocrCanvas.width = canvas.width;
  ocrCanvas.height = canvas.height;
  const o = ocrCanvas.getContext("2d")!;
  o.filter = "grayscale(1) contrast(1.4)";
  o.drawImage(canvas, 0, 0);
  return { canvas: ocrCanvas, jpeg };
}

async function localLines(canvas: HTMLCanvasElement, onProgress?: (p: number) => void): Promise<OcrLine[]> {
  const worker = await getWorker(onProgress);
  const { data } = await worker.recognize(canvas, {}, { text: true, blocks: true });
  const lines: OcrLine[] = [];
  type L = { text: string; confidence: number };
  for (const b of (data.blocks ?? []) as { paragraphs: { lines: L[] }[] }[]) {
    for (const p of b.paragraphs) for (const l of p.lines) if (l.text.trim()) lines.push({ text: l.text.trim(), confidence: l.confidence / 100 });
  }
  if (!lines.length && data.text) {
    for (const t of data.text.split("\n")) if (t.trim()) lines.push({ text: t.trim(), confidence: (data.confidence ?? 60) / 100 });
  }
  return lines;
}

/** Opt-in smart reading: the server asks a vision model to TRANSCRIBE sign text; the local parser decides. */
async function smartLines(jpeg: Blob): Promise<OcrLine[] | null> {
  const fd = new FormData();
  fd.append("image", jpeg, "sign.jpg");
  const r = await fetch("/api/read-sign", { method: "POST", body: fd }).catch(() => null);
  if (!r || !r.ok) return null;
  const j = await r.json();
  return Array.isArray(j.lines) ? (j.lines as OcrLine[]) : null;
}

export async function smartReadingAvailable(): Promise<boolean> {
  try { return (await (await fetch("/api/read-sign")).json()).available === true; } catch { return false; }
}

export type ReadResult = { parsed: Parsed; lines: OcrLine[]; jpeg: Blob; engine: "smart" | "local" };

export async function readImage(file: Blob, opts: { smart: boolean; onProgress?: (p: number) => void }): Promise<ReadResult> {
  const { canvas, jpeg } = await prepare(file);
  if (opts.smart && navigator.onLine) {
    const lines = await smartLines(jpeg);
    if (lines) {
      const parsed = parseSignage(lines);
      // Smart reading found nothing usable? fall back to on-device OCR rather than give up.
      if (parsed.floor.length || parsed.zone.length || parsed.spot.length) return { parsed, lines, jpeg, engine: "smart" };
    }
  }
  const lines = await localLines(canvas, opts.onProgress);
  return { parsed: parseSignage(lines), lines, jpeg, engine: "local" };
}

export async function readSign(file: Blob, onProgress?: (p: number) => void): Promise<{ parsed: Parsed; lines: OcrLine[]; jpeg: Blob }> {
  const { canvas, jpeg } = await prepare(file);
  const worker = await getWorker(onProgress);
  const { data } = await worker.recognize(canvas, {}, { text: true, blocks: true });
  const lines: OcrLine[] = [];
  type L = { text: string; confidence: number };
  for (const b of (data.blocks ?? []) as { paragraphs: { lines: L[] }[] }[]) {
    for (const p of b.paragraphs) for (const l of p.lines) if (l.text.trim()) lines.push({ text: l.text.trim(), confidence: l.confidence / 100 });
  }
  if (!lines.length && data.text) {
    for (const t of data.text.split("\n")) if (t.trim()) lines.push({ text: t.trim(), confidence: (data.confidence ?? 60) / 100 });
  }
  return { parsed: parseSignage(lines), lines, jpeg };
}
