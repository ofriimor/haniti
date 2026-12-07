// Opt-in "smart reading": a vision model TRANSCRIBES the sign photo into text lines.
// It does not decide the floor/zone/spot — the deterministic parser does (spec: no LLM as location truth).
// The image is processed in memory and never stored or logged. Requires ANTHROPIC_API_KEY in Vercel env.
import { NextResponse } from "next/server";

export const runtime = "nodejs";
export const maxDuration = 30;

const MODEL = process.env.ANTHROPIC_MODEL ?? "claude-haiku-5-5";
const PROMPT = `You are reading a photo taken inside a parking garage, most likely in Israel.
Transcribe ONLY text that is actually printed on parking signage visible in the photo: floor/level signs, zone letters or colours, parking spot numbers, elevator/stairs/exit signs.
Rules:
- Copy the text exactly as printed. Hebrew must be in normal logical reading order (e.g. "קומה 2-", "אזור כחול").
- Do NOT guess or complete text you cannot read. Do NOT invent a floor, zone or number.
- IGNORE licence plates, ads, shop names on posters, and any text on vehicles.
- If a zone is indicated only by a solid colour with no text, add a line "אזור <colour in Hebrew>" and set confidence 0.5.
Return JSON only: {"lines":[{"text":"...","confidence":0.0-1.0}]}. If no sign text is readable return {"lines":[]}.`;

const hits = new Map<string, number[]>();
function limited(ip: string) {
  const now = Date.now();
  const arr = (hits.get(ip) ?? []).filter((t) => now - t < 60_000);
  arr.push(now); hits.set(ip, arr);
  return arr.length > 12;
}

export async function GET() {
  return NextResponse.json({ available: !!process.env.ANTHROPIC_API_KEY });
}

export async function POST(req: Request) {
  const key = process.env.ANTHROPIC_API_KEY;
  if (!key) return NextResponse.json({ error: "smart_reading_not_configured" }, { status: 501 });
  if (limited(req.headers.get("x-forwarded-for")?.split(",")[0] ?? "anon")) return NextResponse.json({ error: "rate_limited" }, { status: 429 });
  const form = await req.formData().catch(() => null);
  const file = form?.get("image");
  if (!(file instanceof Blob) || file.size > 4_000_000) return NextResponse.json({ error: "bad_image" }, { status: 400 });
  const b64 = Buffer.from(await file.arrayBuffer()).toString("base64");
  const r = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: { "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json" },
    body: JSON.stringify({
      model: MODEL, max_tokens: 400,
      messages: [{ role: "user", content: [
        { type: "image", source: { type: "base64", media_type: file.type || "image/jpeg", data: b64 } },
        { type: "text", text: PROMPT },
      ] }],
    }),
    signal: AbortSignal.timeout(25_000),
  }).catch(() => null);
  if (!r || !r.ok) return NextResponse.json({ error: "upstream_failed", status: r?.status ?? 0 }, { status: 502 });
  const data = await r.json();
  const text: string = (data.content ?? []).map((c: { text?: string }) => c.text ?? "").join("");
  const m = text.match(/\{[\s\S]*\}/);
  try {
    const parsed = JSON.parse(m ? m[0] : "{}");
    const lines = Array.isArray(parsed.lines) ? parsed.lines
      .filter((l: { text?: unknown }) => typeof l.text === "string" && l.text.trim())
      .slice(0, 20)
      .map((l: { text: string; confidence?: number }) => ({ text: l.text.slice(0, 80), confidence: Math.max(0, Math.min(1, Number(l.confidence ?? 0.8))) })) : [];
    return NextResponse.json({ lines, engine: MODEL }, { headers: { "Cache-Control": "no-store" } });
  } catch {
    return NextResponse.json({ lines: [], engine: MODEL });
  }
}
