// "Where am I?" — nearest parking facility (OpenStreetMap/Overpass) + street address (Nominatim).
// POST body (not query string) so coordinates never land in request logs. Nothing is stored.
import { NextResponse } from "next/server";

export const runtime = "nodejs";
const UA = "Haniti/0.2 (https://haniti.vercel.app; parking-location app)";

type Facility = { name: string; distanceM: number; underground: boolean; levels: number | null; source: "tel_aviv" | "openstreetmap"; status: string | null };

function dist(a: number, b: number, c: number, d: number) {
  const R = 6371008.8, r = Math.PI / 180;
  const x = Math.sin(((c - a) * r) / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin(((d - b) * r) / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(x));
}

let lastLookup = "none";

/** Tel Aviv-Yafo municipal GIS (verified layers 970 Ahuzot HaHof lots with live status, 556 public lots). */
async function telAviv(lat: number, lon: number): Promise<Facility | null> {
  const base = "https://gisn.tel-aviv.gov.il/ArcGIS/rest/services/IView2/MapServer";
  const params = new URLSearchParams({ geometry: `${lon},${lat}`, geometryType: "esriGeometryPoint", inSR: "4326",
    distance: "150", units: "esriSRUnit_Meter", outSR: "4326", outFields: "*", returnGeometry: "true", f: "json" });
  for (const layer of [970, 556]) {
    try {
      const r = await fetch(`${base}/${layer}/query?${params}`, { headers: { "User-Agent": UA }, signal: AbortSignal.timeout(6000) });
      lastLookup = `tlv${layer}:${r.status}`;
      if (!r.ok) continue;
      const feats = ((await r.json()).features ?? []) as { attributes: Record<string, unknown>; geometry?: { x: number; y: number } }[];
      const c = feats.map((f) => {
        const a = f.attributes;
        const name = String((layer === 970 ? a.shem_chenyon : a.name) ?? "").trim();
        const flat = Number(layer === 970 ? a.lat : f.geometry?.y), flon = Number(layer === 970 ? a.lon : f.geometry?.x);
        return { name, d: Number.isFinite(flat) ? dist(lat, lon, flat, flon) : 9e9, status: layer === 970 ? String(a.status_chenyon ?? "") : "" };
      }).filter((x) => x.name).sort((a, b) => a.d - b.d)[0];
      if (c) return { name: c.name, distanceM: Math.round(c.d), underground: false, levels: null, source: "tel_aviv", status: c.status || null };
    } catch (e) { lastLookup = `tlv${layer}:${(e as Error).name}`; }
  }
  return null;
}

/** OpenStreetMap via Nominatim structured search (amenity=parking inside a small box). */
async function osm(lat: number, lon: number): Promise<Facility | null> {
  const d = 0.0015;
  const q = new URLSearchParams({ amenity: "parking", format: "jsonv2", bounded: "1", limit: "10", "accept-language": "he",
    viewbox: `${lon - d},${lat + d},${lon + d},${lat - d}` });
  try {
    const r = await fetch(`https://nominatim.openstreetmap.org/search?${q}`, { headers: { "User-Agent": UA }, signal: AbortSignal.timeout(6000) });
    lastLookup += ` osm:${r.status}`;
    if (!r.ok) return null;
    const items = (await r.json()) as { name?: string; lat: string; lon: string }[];
    const c = items.filter((i) => i.name).map((i) => ({ name: i.name!, d: dist(lat, lon, +i.lat, +i.lon) })).sort((a, b) => a.d - b.d)[0];
    return c ? { name: c.name, distanceM: Math.round(c.d), underground: false, levels: null, source: "openstreetmap", status: null } : null;
  } catch (e) { lastLookup += ` osm:${(e as Error).name}`; return null; }
}

async function facility(lat: number, lon: number): Promise<Facility | null> {
  return (await telAviv(lat, lon)) ?? (await osm(lat, lon));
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
    attribution: "© OpenStreetMap contributors · מקור: עיריית תל אביב-יפו",
    facility_lookup: lastLookup,
  }, { headers: { "Cache-Control": "no-store" } });
}
