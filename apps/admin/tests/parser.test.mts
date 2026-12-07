// Runs the SAME shared vectors as the Python and Swift suites against the TypeScript parser.
import { readFileSync } from "node:fs";
import { parseSignage, best, type FloorValue } from "../lib/signage.ts";

const cases = JSON.parse(readFileSync(new URL("../../../packages/contracts/test_vectors/ocr_cases.json", import.meta.url), "utf8")).cases;
let fail = 0;
for (const c of cases) {
  const r = parseSignage(c.lines);
  const e = c.expect;
  const floor = best(r.floor)?.value as FloorValue | undefined;
  const v = (k: "zone" | "spot" | "colour") => (best(r[k])?.value as string | undefined) ?? null;
  const checks: [string, unknown, unknown][] = [];
  if ("floor_label" in e) checks.push(["floor_label", floor?.label ?? null, e.floor_label]);
  if ("floor_level" in e) checks.push(["floor_level", floor ? floor.level : null, e.floor_level]);
  for (const k of ["zone", "spot", "colour"] as const) if (k in e) checks.push([k, v(k), e[k]]);
  if ("elevators_count" in e) checks.push(["elevators", r.elevator.length, e.elevators_count]);
  if ("rejected_reason" in e) checks.push(["rejected", r.rejected.some((x) => x.reason === e.rejected_reason), true]);
  if ("conflicts" in e) checks.push(["conflicts", JSON.stringify(r.conflicts), JSON.stringify(e.conflicts)]);
  for (const [name, got, want] of checks) {
    if (got !== want) { fail++; console.log(`FAIL ${c.id} ${name}: got ${JSON.stringify(got)} want ${JSON.stringify(want)}`); }
  }
}
console.log(`${cases.length - 0} vectors, ${fail} failures`);
process.exit(fail ? 1 : 0);
