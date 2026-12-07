// "Where am I?" — nearest parking facility (OpenStreetMap/Overpass) + street address (Nominatim).
// POST body (not query string) so coordinates never land in request logs. Nothing is stored.
import { NextResponse } from "next/server";

export const runtime = "nodejs";
const UA = "Haniti/0.2 (https://haniti.vercel.app; parking-location app)";

type Facility = { name: string; distanceM: number; underground: boolean; levels: number | null; source: "openstreetmap" };

function dist(a: number, b: number, c: number, d: number) {
  const R = 6371008.8, r = Math.PI / 180;
  const x = Math.sin(((c - a) * r) / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin(((d - b) * r) / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(x));
}

const OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"];
let lastOverpassStatus = "unused";

async function overpass(q: string): Promise<{ elements?: unknown[] } | null> {
  for (const url of OVERPASS) {
    try {
      const r = await fetch(url, {
        method: "POST", headers: { "User-Agent": UA, "Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded" },
        body: "data=" + encodeURIComponent(q), signal: AbortSignal.timeout(7000),
      });
      lastOverpassStatus = `${new URL(url).host}:${r.status}`;
      if (r.ok) return await r.json();
    } catch (e) { lastOverpassStatus = `${new URL(url).host}:${(e as Error).name}`; }
  }
  return null;
}

async function facility(lat: number, lon: number): Promise<Facility | null> {
  const q = `[out:json][timeout:8];nwr(around:150,${lat},${lon})["amenity"="parking"];out center tags 30;`;
  const j = await overpass(q);
  if (!j) return null;
  const els = (j.elements ?? []) as { lat?: number; lon?: number; center?: { lat: number; lon: number }; tags?: Record<string, string> }[];
  const cands = els.map((e) => {
    const c = e.center ?? { lat: e.lat!, lon: e.lon! };
    const t = e.tags ?? {};
    const name = t["name:he"] || t.name || t.operator || "";
    return { name, distanceM: Math.round(dist(lat, lon, c.lat, c.lon)), underground: t.parking === "underground" || t.location === "underground",
      levels: Number(t.levels) || null, source: "openstreetmap" as const, named: !!name };
  });
  cands.sort((a, b) => Number(b.named) - Number(a.named) || a.distanceM - b.distanceM);
  const best = cands.find((c) => c.named) ?? null;
  return best ? { name: best.name, distanceM: best.distanceM, underground: best.underground, levels: best.levels, source: best.source } : null;
}

async function address(lat: number, lon: number): Promise<string | null> {
  const r = await fetch(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=18&accept-language=he&lat=${lat}&lon=${lon}`, {
    headers: { "User-Agent": UA }, signal: AbortSignal.timeout(6000),
  });
  if (!r.ok) return null;
  const a = (await r.json()).address ?? {};
  const street = [a.road, a.house_number].filter(Boolean).join(" ");
  const place = a.city || a.town || a.village || a.suburb || "";
  return [street, place].filter(Boolean).join(", ") || null;
}

export async function POST(req: Request) {
  let lat: number, lon: number;
  try { ({ lat, lon } = await req.json()); } catch { return NextResponse.json({ error: "bad_request" }, { status: 400 }); }
  if (typeof lat !== "number" || typeof lon !== "number" || lat < 29 || lat > 34 || lon < 34 || lon > 36) {
    return NextResponse.json({ error: "outside_supported_region" }, { status: 422 });
  }
  const [f, a] = await Promise.allSettled([facility(lat, lon), address(lat, lon)]);
  return NextResponse.json({
    facility: f.status === "fulfilled" ? f.value : null,
    address: a.status === "fulfilled" ? a.value : null,
    attribution: "© OpenStreetMap contributors",
    facility_lookup: lastOverpassStatus,
  }, { headers: { "Cache-Control": "no-store" } });
}
