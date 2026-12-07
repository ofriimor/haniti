"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { deleteAll, deleteSession, emptyField, getPhoto, getSettings, listSessions, saveSession, savePhoto, type Field, type Session } from "@/lib/db";
import { ContextBanner, LiveScan, MemoryCard, SettingsSheet, previousHere, useQuietPosition } from "./Smart";
import { bearingDeg, distanceM, getFix, links } from "@/lib/geo";
import { best, type FloorValue, type Parsed } from "@/lib/signage";

const COLOUR_HE: Record<string, string> = {
  blue: "כחול", red: "אדום", green: "ירוק", yellow: "צהוב", orange: "כתום", purple: "סגול", pink: "ורוד",
  white: "לבן", black: "שחור", gray: "אפור", light_blue: "תכלת", brown: "חום", turquoise: "טורקיז",
};
const STATUS: Record<string, { label: string; cls: string }> = {
  verified: { label: "אושר על ידך", cls: "ok" },
  observed: { label: "נקרא מהשלט", cls: "ok" },
  conflict: { label: "לא חד־משמעי, כדאי לבדוק", cls: "warn" },
  unknown: { label: "לא ידוע", cls: "muted" },
};

function ago(ms: number): string {
  const m = Math.round((Date.now() - ms) / 60000);
  if (m < 1) return "עכשיו";
  if (m < 60) return `לפני ${m} דק׳`;
  const h = Math.floor(m / 60);
  if (h < 24) return `לפני ${h} שע׳`;
  return new Date(ms).toLocaleDateString("he-IL", { day: "numeric", month: "numeric" });
}

const display = (f: Field<FloorValue> | Field<string>, kind?: "zone"): string | null => {
  if (f.value == null) return null;
  if (typeof f.value === "string") return kind === "zone" && COLOUR_HE[f.value] ? COLOUR_HE[f.value] : f.value;
  return f.value.label;
};

function applyOcr(s: Session, p: Parsed): Session {
  const next = { ...s };
  const take = <T,>(name: "floor" | "zone" | "spot", current: Field<T>): Field<T> => {
    if (current.source === "user") return current;           // never overwrite a user correction
    const b = best(p[name]);
    if (!b) return current;
    return { value: b.value as T, status: p.conflicts.includes(name) ? "conflict" : "observed", source: "ocr", raw: b.raw };
  };
  next.floor = take("floor", s.floor);
  next.zone = take("zone", s.zone);
  next.spot = take("spot", s.spot);
  next.colour = (best(p.colour)?.value as string | undefined) ?? s.colour;
  next.landmarks = [...new Set([...s.landmarks, ...p.elevator.map((e) => e.value as string), ...p.landmarks.map((l) => l.value as string)])].slice(0, 4);
  return next;
}

export default function HanitiApp() {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [ready, setReady] = useState(false);
  const [saving, setSaving] = useState(false);
  const [ocr, setOcr] = useState<{ busy: boolean; progress: number; msg?: string }>({ busy: false, progress: 0 });
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [guide, setGuide] = useState(false);
  const [edit, setEdit] = useState<null | "floor" | "zone" | "spot">(null);
  const [showHistory, setShowHistory] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [scanOpen, setScanOpen] = useState(false);
  const [smartAvailable, setSmartAvailable] = useState(false);
  const [memoryDismissed, setMemoryDismissed] = useState<string | null>(null);
  const autoRan = useRef(false);

  const active = sessions.find((s) => s.status === "active") ?? null;
  const here = useQuietPosition(!!active && !guide);
  const prev = active && !active.floor.value && !active.zone.value && memoryDismissed !== active.id ? previousHere(sessions, active) : null;

  const reload = useCallback(async () => { setSessions(await listSessions()); setReady(true); }, []);
  useEffect(() => { reload(); }, [reload]);
  useEffect(() => { import("@/lib/ocr").then((m) => m.smartReadingAvailable()).then(setSmartAvailable).catch(() => {}); }, []);
  // Zero-touch path: a Shortcuts automation ("When CarPlay/Bluetooth disconnects → open haniti.vercel.app/?save=1").
  useEffect(() => {
    if (!ready || autoRan.current) return;
    const url = new URL(location.href);
    if (url.searchParams.get("save") !== "1") return;
    autoRan.current = true;
    url.searchParams.delete("save");
    history.replaceState(null, "", url.pathname + url.search);
    const recent = sessions.find((s) => s.status === "active" && Date.now() - s.parkedAt < 120_000);
    if (!recent) saveParking(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready]);
  useEffect(() => {
    if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  }, []);
  useEffect(() => {
    let url: string | null = null;
    (async () => {
      if (active?.hasPhoto) { const b = await getPhoto(active.id); if (b) { url = URL.createObjectURL(b); setPhotoUrl(url); return; } }
      setPhotoUrl(null);
    })();
    return () => { if (url) URL.revokeObjectURL(url); };
  }, [active?.id, active?.hasPhoto]);
  useEffect(() => { if (toast) { const t = setTimeout(() => setToast(null), 3500); return () => clearTimeout(t); } }, [toast]);

  async function update(s: Session) { await saveSession(s); await reload(); }

  async function lookupPlace(s: Session) {
    if (s.lat == null || s.lon == null || !navigator.onLine) return;
    try {
      const r = await fetch("/api/place", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ lat: s.lat, lon: s.lon }) });
      if (!r.ok) return;
      const j = await r.json();
      const fresh = (await listSessions()).find((x) => x.id === s.id);
      if (!fresh) return;
      const near = j.facility && j.facility.distanceM <= Math.max(60, (s.accuracy ?? 0) + 30);
      await update({ ...fresh, placeName: near ? j.facility.name : null, address: j.address ?? null });
    } catch { /* offline or provider down: the app works without it */ }
  }

  async function saveParking(auto = false) {
    setSaving(true);
    let lat: number | null = null, lon: number | null = null, acc: number | null = null;
    try {
      const p = await getFix();
      lat = p.coords.latitude; lon = p.coords.longitude; acc = Math.round(p.coords.accuracy);
    } catch { /* no location: still save, photo can fill floor/zone/spot */ }
    for (const s of sessions.filter((x) => x.status === "active")) await saveSession({ ...s, status: "retrieved", retrievedAt: Date.now() });
    const s: Session = {
      id: crypto.randomUUID(), parkedAt: Date.now(), lat, lon, accuracy: acc, status: "active",
      floor: emptyField(), zone: emptyField(), spot: emptyField(), colour: null, landmarks: [],
      hasPhoto: false, photoPromptDismissed: false, note: "", auto,
    };
    await update(s);
    setSaving(false);
    setToast(lat == null ? "החניה נשמרה בלי מיקום. סריקה של השלט תעזור." : auto ? "החניה נשמרה אוטומטית" : "החניה נשמרה");
    lookupPlace(s);
  }

  async function onPhoto(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file || !active) return;
    setOcr({ busy: true, progress: 0, msg: "טוען את מנוע הזיהוי…" });
    try {
      const { readImage } = await import("@/lib/ocr");
      const smart = getSettings().smartReading && smartAvailable;
      if (smart) setOcr({ busy: true, progress: 0.3, msg: "קריאה חכמה של השלט…" });
      const r = await readImage(file, { smart, onProgress: (p) => setOcr({ busy: true, progress: p, msg: "קורא את השלט…" }) });
      await applyReading(r.jpeg, r.parsed, r.engine);
    } catch {
      // Keep the photo even when OCR fails.
      try {
        const { prepare } = await import("@/lib/ocr");
        const { jpeg } = await prepare(file);
        await savePhoto(active.id, jpeg);
        await update({ ...active, hasPhoto: true, photoPromptDismissed: true });
      } catch { /* ignore */ }
      setOcr({ busy: false, progress: 0, msg: "הזיהוי נכשל, אבל התמונה נשמרה. אפשר להקליד ידנית." });
    }
  }

  async function applyReading(jpeg: Blob, parsed: Parsed, engine: "smart" | "local") {
    const cur = (await listSessions()).find((x) => x.status === "active");
    if (!cur) return;
    await savePhoto(cur.id, jpeg);
    const next = applyOcr({ ...cur, hasPhoto: true, photoPromptDismissed: true, engine }, parsed);
    await update(next);
    const found = [display(next.floor), display(next.zone, "zone"), display(next.spot)].filter(Boolean);
    setOcr({ busy: false, progress: 1, msg: found.length ? undefined : "לא הצלחנו לקרוא קומה או אזור. התמונה נשמרה, ואפשר להקליד ידנית." });
    if (found.length) setToast(`זוהה: ${found.join(" · ")}`);
  }

  async function useMemory(p: Session) {
    if (!active) return;
    await update({ ...active,
      floor: p.floor.value ? { value: p.floor.value, status: "verified", source: "user" } : active.floor,
      zone: p.zone.value ? { value: p.zone.value, status: "verified", source: "user" } : active.zone,
      photoPromptDismissed: true });
    setToast("עודכן לפי החניה הקודמת שלכם כאן");
  }

  async function saveEdit(field: "floor" | "zone" | "spot", raw: string) {
    if (!active) return;
    const v = raw.trim().toUpperCase();
    const next = { ...active };
    if (!v) next[field] = emptyField() as never;
    else if (field === "floor") {
      const n = Number(v);
      next.floor = { value: { label: v, level: Number.isInteger(n) ? n : null }, status: "verified", source: "user" };
    } else next[field] = { value: v, status: "verified", source: "user" };
    await update(next);
    setEdit(null);
  }

  if (!ready) return <div className="app"><div className="splash">חניתי</div></div>;

  return (
    <div className="app" dir="rtl" lang="he">
      <header className="top">
        <div>
          <p className="eyebrow">{new Date().toLocaleDateString("he-IL", { weekday: "long", day: "numeric", month: "long" })}</p>
          <h1>חניתי</h1>
        </div>
        <button className="gear" onClick={() => setSettingsOpen(true)} aria-label="הגדרות ושמירה אוטומטית">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
            <circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
          </svg>
        </button>
      </header>

      {!active && (
        <section className="card hero">
          <div className="app-icon" aria-hidden><b>P</b></div>
          <h2>איפה חניתי? כאן.</h2>
          <p className="muted">כשאתם יוצאים מהרכב, לחצו פעם אחת ונשמור את המקום. את הקומה אפשר לבחור בנגיעה, בלי לצלם.</p>
          <button className="primary big" onClick={() => saveParking()} disabled={saving}>
            {saving ? "מאתר מיקום…" : "שמרו חניה כאן"}
          </button>
          <p className="small muted">המידע נשמר רק בטלפון שלכם.</p>
          <button className="link small" onClick={() => setSettingsOpen(true)}>רוצים שזה יקרה לבד כשאתם יוצאים מהרכב? ←</button>
        </section>
      )}

      {active && (
        <section className="card">
          <ContextBanner s={active} here={here} onGuide={() => setGuide(true)}
            onFound={async () => { await update({ ...active, status: "retrieved", retrievedAt: Date.now() }); setToast("מעולה, סימנו שמצאתם את הרכב"); }} />
          {(active.placeName || active.address) && (
            <div className="place">
              {active.placeName && <strong>{active.placeName}</strong>}
              {active.address && <div className="small muted">{active.address}</div>}
            </div>
          )}
          <div className="row between">
            <div className="meta">
              <div className="muted small">חניתם {ago(active.parkedAt)}{active.auto ? " · נשמר אוטומטית" : ""}</div>
              <div className="small muted">
                {active.lat == null ? "בלי מיקום GPS" : active.accuracy && active.accuracy > 50
                  ? `מיקום משוער (±${active.accuracy} מ׳), ייתכן שזו כניסת החניון` : `מיקום GPS (±${active.accuracy ?? "?"} מ׳)`}
              </div>
            </div>
            {active.colour && <span className="pill">צבע: {COLOUR_HE[active.colour] ?? active.colour}</span>}
          </div>

          <div className="fields">
            {(["floor", "zone", "spot"] as const).map((k) => {
              const f = active[k] as Field<FloorValue> | Field<string>;
              const v = display(f, k === "zone" ? "zone" : undefined);
              const st = STATUS[f.status];
              return (
                <button key={k} className={`field ${k === "floor" ? "sign" : ""}`} onClick={() => setEdit(k)} aria-label={`עריכת ${k === "floor" ? "קומה" : k === "zone" ? "אזור" : "מספר חניה"}`}>
                  <span className="label">{k === "floor" ? "קומה" : k === "zone" ? "אזור" : "מספר"}</span>
                  <span className={`value ${v ? "" : "empty"} ${v && v.length > 3 ? "long" : ""}`} dir="ltr">{v ?? "—"}</span>
                  <span className={`chip ${st.cls}`}>{st.label}</span>
                </button>
              );
            })}
          </div>

          {active.floor.source !== "ocr" && active.floor.status !== "conflict" && (
            <FloorPick current={display(active.floor)} onPick={(label) => saveEdit("floor", label)} />
          )}

          {photoUrl && <img className="photo" src={photoUrl} alt="תמונת השלט ששמרתם" />}
          {active.landmarks.length > 0 && <p className="small muted">ציוני דרך: {active.landmarks.join(" · ")}</p>}

          {ocr.busy && (
            <div className="progress" role="status">
              <span>{ocr.msg}</span>
              <div className="bar"><span style={{ width: `${Math.round(ocr.progress * 100)}%` }} /></div>
            </div>
          )}
          {!ocr.busy && ocr.msg && <p className="note warn">{ocr.msg}</p>}

          {prev && <MemoryCard prev={prev} onUse={() => useMemory(prev)} onDismiss={() => setMemoryDismissed(active.id)} />}

          {!prev && !active.hasPhoto && !active.photoPromptDismissed && !ocr.busy && (
            <div className="prompt">
              <p>רוצים גם אזור ומספר? סריקה קצרה של השלט ונשמור הכל.</p>
              <div className="row">
                <button className="secondary" onClick={() => setScanOpen(true)}>סרקו את השלט</button>
                <button className="link" onClick={() => update({ ...active, photoPromptDismissed: true })}>לא עכשיו</button>
              </div>
            </div>
          )}

          <button className="primary big" onClick={() => setGuide(true)}>קחו אותי לרכב</button>
          <div className="row actions">
            <button className="secondary" onClick={() => setScanOpen(true)} disabled={ocr.busy}>
              {active.hasPhoto ? "סריקה נוספת" : "סרקו את השלט"}
            </button>
            <button className="secondary" onClick={async () => { await update({ ...active, status: "retrieved", retrievedAt: Date.now() }); setGuide(false); setToast("מעולה, סימנו שמצאתם את הרכב"); }}>
              מצאתי את הרכב
            </button>
          </div>
          <div className="row between">
            <button className="link small" onClick={() => fileRef.current?.click()}>או בחרו תמונה קיימת</button>
            <button className="link small" onClick={() => saveParking()}>חניתי במקום אחר, שמרו מחדש</button>
          </div>
        </section>
      )}

      <input ref={fileRef} type="file" accept="image/*" hidden onChange={onPhoto} />

      <h2 className="section-title">היסטוריה</h2>
      <ul className="list">
        <li>
          <button className="disclosure" onClick={() => setShowHistory((v) => !v)} aria-expanded={showHistory}>
            <span>{sessions.length ? `${sessions.length} חניות שמורות` : "עוד אין חניות"}</span>
            <span className="muted" aria-hidden>{showHistory ? "⌃" : "⌄"}</span>
          </button>
        </li>
        {showHistory && sessions.map((s) => (
          <li key={s.id}>
            <div className="meta">
              <div>{new Date(s.parkedAt).toLocaleString("he-IL", { weekday: "short", day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" })}</div>
              <div className="small muted">{s.placeName ?? <span dir="ltr">{[display(s.floor), display(s.zone, "zone"), display(s.spot)].filter(Boolean).join(" · ") || "—"}</span>}</div>
            </div>
            <div className="row">
              {s.status === "active" && <span className="pill">פעילה</span>}
              <button className="link small danger" onClick={async () => { await deleteSession(s.id); await reload(); }}>מחיקה</button>
            </div>
          </li>
        ))}
        {showHistory && sessions.length > 0 && (
          <li><button className="link small danger" onClick={async () => { if (confirmDelete()) { await deleteAll(); await reload(); } }}>מחיקת כל המידע מהטלפון</button></li>
        )}
      </ul>
      <div style={{ height: 16 }} />

      <InstallHint />

      <footer className="foot small muted">
        המיקום והתמונות נשמרים רק בטלפון. גרסת ווב: שמירה בלחיצה אחת (זיהוי אוטומטי זמין רק באפליקציית iPhone).
      </footer>

      {guide && active && <Guidance s={active} photoUrl={photoUrl} onClose={() => setGuide(false)} />}
      {edit && active && <EditDialog field={edit} initial={display(active[edit] as Field<string>) ?? ""} onSave={(v) => saveEdit(edit, v)} onClose={() => setEdit(null)} />}
      {toast && <div className="toast" role="status">{toast}</div>}
      {scanOpen && <LiveScan smart={getSettings().smartReading && smartAvailable}
        onDone={async (photo, parsed, engine) => { setScanOpen(false); setOcr({ busy: true, progress: 1, msg: "שומר…" }); await applyReading(photo, parsed, engine); }}
        onClose={() => setScanOpen(false)} />}
      {settingsOpen && <SettingsSheet smartAvailable={smartAvailable} onClose={() => setSettingsOpen(false)} />}
    </div>
  );
}

function confirmDelete(): boolean {
  // Inline two-step confirmation without window.confirm (blocking dialogs are avoided).
  const k = "haniti.confirmDelete";
  const now = Date.now();
  const last = Number(sessionStorage.getItem(k) ?? 0);
  if (now - last < 5000) { sessionStorage.removeItem(k); return true; }
  sessionStorage.setItem(k, String(now));
  alertSoft("לחצו שוב תוך 5 שניות כדי למחוק הכל");
  return false;
}
function alertSoft(msg: string) {
  const el = document.createElement("div");
  el.className = "toast"; el.textContent = msg; el.setAttribute("role", "status");
  document.body.appendChild(el); setTimeout(() => el.remove(), 3000);
}

function EditDialog({ field, initial, onSave, onClose }: { field: "floor" | "zone" | "spot"; initial: string; onSave: (v: string) => void; onClose: () => void }) {
  const [v, setV] = useState(initial);
  const title = field === "floor" ? "קומה" : field === "zone" ? "אזור" : "מספר חניה";
  const hint = field === "floor" ? "כמו בשלט, למשל ‎-2 או B3" : field === "zone" ? "למשל C או כחול" : "למשל 147 או C124";
  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <form className="sheet" onClick={(e) => e.stopPropagation()} onSubmit={(e) => { e.preventDefault(); onSave(v); }}>
        <h3>{title}</h3>
        <input autoFocus dir="ltr" value={v} onChange={(e) => setV(e.target.value)} placeholder={hint} aria-label={title} />
        <p className="small muted">{hint}. השאירו ריק כדי למחוק.</p>
        <div className="row">
          <button type="submit" className="primary">שמירה</button>
          <button type="button" className="link" onClick={onClose}>ביטול</button>
        </div>
      </form>
    </div>
  );
}

function Guidance({ s, photoUrl, onClose }: { s: Session; photoUrl: string | null; onClose: () => void }) {
  const [here, setHere] = useState<GeolocationCoordinates | null>(null);
  const [heading, setHeading] = useState<number | null>(null);
  const [compassAsk, setCompassAsk] = useState(false);

  useEffect(() => {
    if (!("geolocation" in navigator)) return;
    const id = navigator.geolocation.watchPosition((p) => setHere(p.coords), () => {}, { enableHighAccuracy: true, maximumAge: 5000 });
    return () => navigator.geolocation.clearWatch(id);
  }, []);

  useEffect(() => {
    const D = DeviceOrientationEvent as unknown as { requestPermission?: () => Promise<string> };
    if (typeof D?.requestPermission === "function") { setCompassAsk(true); return; }
    return listenCompass(setHeading);
  }, []);

  const hasLoc = s.lat != null && s.lon != null;
  const dist = hasLoc && here ? distanceM(here.latitude, here.longitude, s.lat!, s.lon!) : null;
  const brg = hasLoc && here ? bearingDeg(here.latitude, here.longitude, s.lat!, s.lon!) : null;
  const arrow = brg != null && heading != null ? brg - heading : null;
  const l = hasLoc ? links(s.lat!, s.lon!) : null;

  return (
    <div className="overlay" role="dialog" aria-label="הדרכה חזרה לרכב">
      <div className="overlay-head">
        <h2>חזרה לרכב</h2>
        <button className="link" onClick={onClose}>סגירה</button>
      </div>

      {(s.placeName || s.address) && <p className="place-line"><strong>{s.placeName}</strong>{s.placeName && s.address ? " · " : ""}{s.address}</p>}
      {hasLoc ? (
        <section className="card">
          <div className="compass">
            <div className="dial" aria-hidden>
              <div className="needle" style={{ transform: `rotate(${arrow ?? 0}deg)`, opacity: arrow == null ? 0.25 : 1 }}>
                <svg viewBox="0 0 24 24" width="52" height="52" fill="currentColor"><path d="M12 2 20 21 12 16.5 4 21z" /></svg>
              </div>
            </div>
            <div>
              <div className="dist" dir="ltr">{dist == null ? "…" : dist < 1000 ? `${Math.round(dist)} מ׳` : `${(dist / 1000).toFixed(1)} ק״מ`}</div>
              <div className="small muted">בקו אווירי{here ? ` · דיוק שלכם ±${Math.round(here.accuracy)} מ׳` : ""}</div>
              {compassAsk && heading == null && (
                <button className="link small" onClick={async () => {
                  const D = DeviceOrientationEvent as unknown as { requestPermission: () => Promise<string> };
                  if ((await D.requestPermission()) === "granted") { setCompassAsk(false); listenCompass(setHeading); }
                }}>הפעלת מצפן</button>
              )}
              {!compassAsk && heading == null && <div className="small muted">אין מצפן זמין. השתמשו במפה.</div>}
            </div>
          </div>
          <iframe className="map" title="מפת מיקום הרכב" src={l!.osmEmbed} loading="lazy" />
          <p className="small muted">המפה נטענת מ-OpenStreetMap. כדי להציג אותה, מיקום החניה נשלח אליהם.</p>
          <div className="row nav">
            <a className="secondary" href={l!.waze} target="_blank" rel="noreferrer">Waze</a>
            <a className="secondary" href={l!.google} target="_blank" rel="noreferrer">Google Maps</a>
            <a className="secondary" href={l!.apple} target="_blank" rel="noreferrer">Apple Maps</a>
          </div>
          {s.accuracy != null && s.accuracy > 50 && <p className="note warn">המיקום נשמר כש-GPS היה חלש. ייתכן שהוא מצביע על כניסת החניון.</p>}
        </section>
      ) : (
        <section className="card"><p className="muted">לא נשמר מיקום GPS לחניה הזו. השתמשו בקומה, באזור ובתמונה.</p></section>
      )}

      <section className="card">
        <h3>בתוך החניון</h3>
        <div className="fields">
          <div className="field static sign"><span className="label">קומה</span><span className="value" dir="ltr">{display(s.floor) ?? "—"}</span></div>
          <div className="field static"><span className="label">אזור</span><span className="value" dir="ltr">{display(s.zone, "zone") ?? "—"}</span></div>
          <div className="field static"><span className="label">מספר</span><span className="value" dir="ltr">{display(s.spot) ?? "—"}</span></div>
        </div>
        {photoUrl && <img className="photo" src={photoUrl} alt="תמונת השלט" />}
        {s.landmarks.length > 0 && <p className="small">ציוני דרך: {s.landmarks.join(" · ")}</p>}
        <p className="small muted">אין מפה פנימית מאומתת לחניון, ולכן אנחנו לא מציגים מסלול בתוך החניון. היעזרו בקומה, באזור ובתמונה.</p>
      </section>
    </div>
  );
}

function listenCompass(set: (h: number) => void): () => void {
  const handler = (e: DeviceOrientationEvent) => {
    const ios = (e as unknown as { webkitCompassHeading?: number }).webkitCompassHeading;
    if (typeof ios === "number") set(ios);
    else if (e.absolute && e.alpha != null) set(360 - e.alpha);
  };
  const evt = "ondeviceorientationabsolute" in window ? "deviceorientationabsolute" : "deviceorientation";
  window.addEventListener(evt, handler as EventListener, true);
  return () => window.removeEventListener(evt, handler as EventListener, true);
}

function InstallHint() {
  const [show, setShow] = useState(false);
  useEffect(() => {
    const standalone = window.matchMedia("(display-mode: standalone)").matches || (navigator as unknown as { standalone?: boolean }).standalone;
    setShow(!standalone && !localStorage.getItem("haniti.installHintDismissed"));
  }, []);
  if (!show) return null;
  const ios = /iPhone|iPad|iPod/.test(navigator.userAgent);
  return (
    <section className="card hint">
      <div className="glyph" aria-hidden>
        <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 3v12M7 8l5-5 5 5M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6" /></svg>
      </div>
      <div>
      <strong>הוסיפו את חניתי למסך הבית</strong>
      <p className="small">{ios ? "בספארי: כפתור השיתוף ↑ ← ״הוספה למסך הבית״." : "בתפריט הדפדפן: ״התקנת אפליקציה״ או ״הוספה למסך הבית״."} כך היא נפתחת כמו אפליקציה ועובדת גם בלי קליטה.</p>
      <button className="link small" onClick={() => { localStorage.setItem("haniti.installHintDismissed", "1"); setShow(false); }}>הבנתי</button>
      </div>
    </section>
  );
}

const FLOORS = ["-4", "-3", "-2", "-1", "0", "1", "2"];
function FloorPick({ current, onPick }: { current: string | null; onPick: (label: string) => void }) {
  return (
    <div className="quick">
      <p className="quick-label">{current ? "קומה נבחרה. לשנות?" : "באיזו קומה חניתם?"}</p>
      <div className="chips" dir="ltr" role="group" aria-label="בחירת קומה">
        {FLOORS.map((f) => (
          <button key={f} className={`chipbtn ${current === f ? "on" : ""}`} aria-pressed={current === f} onClick={() => onPick(f)}>{f}</button>
        ))}
      </div>
    </div>
  );
}
