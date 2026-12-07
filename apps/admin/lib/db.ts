// Local-first storage in the browser (IndexedDB). Nothing here is ever sent to a server.

import type { FloorValue } from "./signage";

export type FieldStatus = "unknown" | "observed" | "verified" | "conflict";
export type Field<T> = { value: T | null; status: FieldStatus; source: "ocr" | "user" | null; raw?: string };

export type Session = {
  id: string;
  parkedAt: number;            // epoch ms
  lat: number | null;
  lon: number | null;
  accuracy: number | null;     // metres
  status: "active" | "retrieved";
  retrievedAt?: number;
  floor: Field<FloorValue>;
  zone: Field<string>;
  spot: Field<string>;
  colour: string | null;
  landmarks: string[];
  hasPhoto: boolean;
  photoPromptDismissed: boolean;
  note: string;
  placeName?: string | null;     // nearest named parking facility (OpenStreetMap), if any
  address?: string | null;       // street address (OpenStreetMap Nominatim)
  auto?: boolean;                // saved by the CarPlay/Bluetooth Shortcut (?save=1)
  engine?: "smart" | "local";    // which reader produced the sign values
};

export type Settings = { smartReading: boolean };
export function getSettings(): Settings {
  try { return { smartReading: false, ...JSON.parse(localStorage.getItem("haniti.settings") ?? "{}") }; } catch { return { smartReading: false }; }
}
export function setSettings(s: Settings) { localStorage.setItem("haniti.settings", JSON.stringify(s)); }

const DB = "haniti";
const VERSION = 1;

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains("sessions")) db.createObjectStore("sessions", { keyPath: "id" });
      if (!db.objectStoreNames.contains("photos")) db.createObjectStore("photos");
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function tx<T>(store: string, mode: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest<T> | void): Promise<T | undefined> {
  const db = await open();
  return new Promise((resolve, reject) => {
    const t = db.transaction(store, mode);
    const s = t.objectStore(store);
    const r = fn(s);
    t.oncomplete = () => resolve(r ? (r.result as T) : undefined);
    t.onerror = () => reject(t.error);
  });
}

export const emptyField = <T,>(): Field<T> => ({ value: null, status: "unknown", source: null });

export async function listSessions(): Promise<Session[]> {
  const all = (await tx<Session[]>("sessions", "readonly", (s) => s.getAll())) ?? [];
  return all.sort((a, b) => b.parkedAt - a.parkedAt);
}
export const saveSession = (s: Session) => tx("sessions", "readwrite", (st) => st.put(s));
export async function deleteSession(id: string) {
  await tx("sessions", "readwrite", (s) => s.delete(id));
  await tx("photos", "readwrite", (s) => s.delete(id));
}
export const savePhoto = (id: string, blob: Blob) => tx("photos", "readwrite", (s) => s.put(blob, id));
export const getPhoto = (id: string) => tx<Blob>("photos", "readonly", (s) => s.get(id));
export async function deleteAll() {
  await tx("sessions", "readwrite", (s) => s.clear());
  await tx("photos", "readwrite", (s) => s.clear());
}
