import "server-only";
import { promises as fs } from "fs";
import path from "path";

export type Metric = { name: string; segment: string; numerator: number | null; denominator: number | null;
  value: number | null; ci_low: number | null; ci_high: number | null; definition?: string | null };
export type Distribution = { name: string; n: number; median: number | null; p90: number | null;
  median_ci: [number | null, number | null]; unit: string };
export type Report = { run_id: string; data_kind: "synthetic" | "laboratory" | "real_world"; banner: string;
  scenario_count: number; ground_truth_parking_events: number; suppressed_low_confidence_candidates: number;
  metrics: Metric[]; distributions: Distribution[]; failures: { scenario: string; type: string; shown?: unknown; truth?: unknown }[];
  not_measurable_on_this_data: string[]; calibration: { detection: { ece: number | null; n: number }; floor: { ece: number | null; n: number } };
  current_session_checks: { passed: number; total: number } };

const API = process.env.PARKTRACE_API_URL;
const TOKEN = process.env.PARKTRACE_ADMIN_TOKEN;

async function api<T>(p: string): Promise<T | null> {
  if (!API || !TOKEN) return null;
  try {
    const r = await fetch(`${API}${p}`, { headers: { Authorization: `Bearer ${TOKEN}` }, cache: "no-store" });
    return r.ok ? ((await r.json()) as T) : null;
  } catch { return null; }
}

/** Reads the latest local report written by scripts/run_evaluation.py (repo/reports). */
export async function latestReport(): Promise<{ report: Report | null; origin: string }> {
  // Vercel/serverless: reports are copied into ./data at build time (scripts/copy-reports.mjs),
  // because files outside the project root are not shipped with the deployment.
  const dir = process.env.PARKTRACE_REPORTS_DIR ?? path.join(process.cwd(), "data");
  try {
    const files = (await fs.readdir(dir)).filter((f) => f.startsWith("evaluation_") && f.endsWith(".json"));
    if (!files.length) return { report: null, origin: dir };
    const stats = await Promise.all(files.map(async (f) => ({ f, m: (await fs.stat(path.join(dir, f))).mtimeMs })));
    const newest = stats.sort((a, b) => b.m - a.m)[0].f;
    return { report: JSON.parse(await fs.readFile(path.join(dir, newest), "utf8")) as Report, origin: `file: ${newest}` };
  } catch { return { report: null, origin: dir }; }
}

export type ProviderHealth = { provider_id: string; status: string; latency_ms: number | null; detail: string | null;
  is_synthetic: boolean; enabled: boolean; checked_at: string };
export async function providerHealth(): Promise<ProviderHealth[] | null> { return api<ProviderHealth[]>("/v1/admin/providers/health"); }
