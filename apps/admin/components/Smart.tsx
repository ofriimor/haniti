"use client";

// "Smart" pieces of Haniti: context-aware banner, garage memory, live sign scanner, settings & Shortcut guide.
import { useEffect, useRef, useState } from "react";
import { getSettings, setSettings, type Session } from "@/lib/db";
import { distanceM } from "@/lib/geo";
import { best, parseSignage, type FloorValue, type Parsed } from "@/lib/signage";

export const APP_URL = "https://haniti.vercel.app";

/** Current position ONLY if permission was already granted — never pops a prompt by itself. */
export function useQuietPosition(enabled: boolean) {
  const [pos, setPos] = useState<GeolocationCoordinates | null>(null);
  useEffect(() => {
    if (!enabled || !("geolocation" in navigator)) return;
    let id: number | null = null;
    (async () => {
      try {
        const st = await navigator.permissions?.query({ name: "geolocation" as PermissionName });
        if (st && st.state !== "granted") return;
      } catch { return; }
      id = navigator.geolocation.watchPosition((p) => setPos(p.coords), () => {}, { enableHighAccuracy: true, maximumAge: 10000 });
    })();
    return () => { if (id != null) navigator.geolocation.clearWatch(id); };
  }, [enabled]);
  return pos;
}

export function ContextBanner({ s, here, onGuide, onFound }: { s: Session; here: GeolocationCoordinates | null; onGuide: () => void; onFound: () => void }) {
  if (!here || s.lat == null || s.lon == null) return null;
  const d = distanceM(here.latitude, here.longitude, s.lat, s.lon);
  const hours = (Date.now() - s.parkedAt) / 3_600_000;
  if (d <= 25 + Math.min(40, (s.accuracy ?? 0) / 2)) {
    return (
      <div className="ctx good">
        <div><strong>נראה שהגעתם לרכב</strong><div className="small">אתם במרחק כ-{Math.round(d)} מ׳ מהמקום שנשמר.</div></div>
        <button className="secondary" onClick={onFound}>מצאתי ✓</button>
      </div>
    );
  }
  return (
    <div className="ctx">
      <div>
        <strong dir="rtl">הרכב במרחק {d < 1000 ? `${Math.round(d)} מ׳` : `${(d / 1000).toFixed(1)} ק״מ`}</strong>
        <div className="small">{hours > 12 ? "החניה נשמרה לפני יותר מ-12 שעות. עדיין שם?" : "לחצו כדי לנווט חזרה."}</div>
      </div>
      <button className="secondary" onClick={onGuide}>נווטו</button>
    </div>
  );
}

/** Garage memory: a previous session saved within 80 m with known floor/zone/spot. */
export function previousHere(all: Session[], s: Session): Session | null {
  if (s.lat == null || s.lon == null) return null;
  return all.find((p) => p.id !== s.id && p.lat != null && p.lon != null
    && distanceM(p.lat, p.lon, s.lat!, s.lon!) <= 80
    && (p.floor.value || p.zone.value || p.spot.value)) ?? null;
}

export function MemoryCard({ prev, onUse, onDismiss }: { prev: Session; onUse: () => void; onDismiss: () => void }) {
  const parts = [prev.floor.value && `קומה ${(prev.floor.value as FloorValue).label}`, prev.zone.value && `אזור ${prev.zone.value}`].filter(Boolean);
  return (
    <div className="prompt">
      <p>חניתם כאן גם ב-{new Date(prev.parkedAt).toLocaleDateString("he-IL", { day: "numeric", month: "numeric" })}{parts.length ? `: ${parts.join(" · ")}` : ""}. אותו מקום הפעם?</p>
      <div className="row">
        <button className="secondary" onClick={onUse}>כן, אותה קומה ואזור</button>
        <button className="link" onClick={onDismiss}>לא</button>
      </div>
    </div>
  );
}

/** Live camera scanner: reads frames until a floor (or zone + spot) is found, then captures automatically. */
export function LiveScan({ smart, onDone, onClose, onPickFile }: { smart: boolean; onDone: (photo: Blob, parsed: Parsed, engine: "smart" | "local") => void; onClose: () => void; onPickFile?: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [status, setStatus] = useState("מפעיל מצלמה…");
  const [found, setFound] = useState<string>("");
  const stop = useRef(false);

  useEffect(() => {
    let stream: MediaStream | null = null;
    stop.current = false;
    (async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment", width: { ideal: 1600 } }, audio: false });
        if (!video.current) return;
        video.current.srcObject = stream;
        await video.current.play();
        setStatus("כוונו את המצלמה לשלט הקומה");
        const { readImage } = await import("@/lib/ocr");
        let tries = 0;
        while (!stop.current && tries < 25) {
          tries++;
          const frame = await grab(video.current);
          if (!frame) { await sleep(500); continue; }
          const r = await readImage(frame, { smart: smart && tries % 2 === 1 });
          const f = best(r.parsed.floor), z = best(r.parsed.zone), sp = best(r.parsed.spot);
          const txt = [f && `קומה ${(f.value as FloorValue).label}`, z && `אזור ${z.value}`, sp && `מספר ${sp.value}`].filter(Boolean).join(" · ");
          if (txt) setFound(txt);
          if (f || (z && sp)) { stop.current = true; onDone(r.jpeg, r.parsed, r.engine); return; }
          setStatus(tries > 6 ? "עדיין מחפש… התקרבו לשלט או צלמו ידנית" : "מחפש שלט…");
          await sleep(smart ? 1200 : 200);
        }
        if (!stop.current) setStatus("לא נמצא שלט. אפשר לצלם ידנית.");
      } catch {
        setStatus("אין גישה למצלמה. אפשר לצלם בכפתור הרגיל.");
      }
    })();
    return () => { stop.current = true; stream?.getTracks().forEach((t) => t.stop()); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function manual() {
    if (!video.current) return;
    const frame = await grab(video.current);
    if (!frame) return;
    stop.current = true;
    setStatus("קורא את התמונה…");
    const { readImage } = await import("@/lib/ocr");
    const r = await readImage(frame, { smart });
    onDone(r.jpeg, r.parsed, r.engine);
  }

  return (
    <div className="scan" role="dialog" aria-label="סריקת שלט">
      <video ref={video} playsInline muted className="scan-video" />
      <div className="scan-frame" aria-hidden />
      <div className="scan-bar">
        <div className="scan-status" role="status">{status}{found && <div className="small">זוהה: <span dir="ltr">{found}</span></div>}</div>
        <div className="row">
          <button className="primary" onClick={manual}>צלמו עכשיו</button>
          {onPickFile && <button className="link light" onClick={() => { stop.current = true; onPickFile(); }}>מהגלריה</button>}
          <button className="link light" onClick={() => { stop.current = true; onClose(); }}>ביטול</button>
        </div>
      </div>
    </div>
  );
}

async function grab(v: HTMLVideoElement): Promise<Blob | null> {
  if (!v.videoWidth) return null;
  const c = document.createElement("canvas");
  c.width = v.videoWidth; c.height = v.videoHeight;
  c.getContext("2d")!.drawImage(v, 0, 0);
  return new Promise((r) => c.toBlob((b) => r(b), "image/jpeg", 0.85));
}
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export function SettingsSheet({ smartAvailable, onClose, onDeleteAll }: { smartAvailable: boolean; onClose: () => void; onDeleteAll: () => Promise<void> }) {
  const [armed, setArmed] = useState(false);
  const [st, setSt] = useState(getSettings());
  const [copied, setCopied] = useState(false);
  const url = `${APP_URL}/?save=1`;
  return (
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet tall" onClick={(e) => e.stopPropagation()}>
        <h3>הגדרות</h3>

        <section className="set">
          <strong>שמירה אוטומטית כשיוצאים מהרכב</strong>
          <p className="small muted">אוטומציה באייפון פותחת את חניתי כשהרכב נכבה, והחניה נשמרת לבד.</p>
          <ol className="small steps">
            <li>פתחו את אפליקציית <b>קיצורים</b> ← <b>אוטומציה</b> ← <b>+</b></li>
            <li>בחרו <b>CarPlay</b> ← <b>מתנתק</b> (או <b>Bluetooth</b> ← הרכב שלכם ← מתנתק)</li>
            <li>בחרו <b>הרץ מיד</b></li>
            <li>פעולה: <b>פתח כתובות URL</b>, והדביקו את הכתובת:</li>
          </ol>
          <div className="row">
            <code className="url" dir="ltr">{url}</code>
            <button className="secondary" onClick={async () => { await navigator.clipboard?.writeText(url); setCopied(true); }}>{copied ? "הועתק ✓" : "העתקה"}</button>
          </div>
          <p className="small muted">עם CarPlay זה רץ בלי לשאול. עם Bluetooth האייפון עשוי לבקש אישור. צריך לאשר לחניתי גישה למיקום פעם אחת.</p>
        </section>

        <section className="set">
          <label className="row between">
            <span><strong>קריאה חכמה של שלטים</strong><br /><span className="small muted">
              קריאה מדויקת יותר בתאורה חלשה. התמונה נשלחת לקריאה בלבד ולא נשמרת.
            </span></span>
            <input type="checkbox" disabled={!smartAvailable} checked={st.smartReading && smartAvailable}
              onChange={(e) => { const n = { ...st, smartReading: e.target.checked }; setSt(n); setSettings(n); }} />
          </label>
          {!smartAvailable && <p className="small note warn">עוד לא הופעל בשרת (חסר מפתח API).</p>}
        </section>

        <section className="set">
          <button className="link danger" onClick={async () => { if (!armed) { setArmed(true); return; } await onDeleteAll(); onClose(); }}>
            {armed ? "לחצו שוב כדי למחוק הכל" : "מחיקת כל המידע מהטלפון"}
          </button>
        </section>

        <button className="primary" onClick={onClose}>סגירה</button>
      </div>
    </div>
  );
}

export { parseSignage };
