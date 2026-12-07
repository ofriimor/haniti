export type Lang = "he" | "en";

const dict = {
  title: { he: "ParkTrace — לוח הערכה", en: "ParkTrace — Evaluation dashboard" },
  overview: { he: "סקירה", en: "Overview" },
  metrics: { he: "מדדים", en: "Metrics" },
  failures: { he: "מקרי כשל", en: "Failures" },
  providers: { he: "ספקים", en: "Providers" },
  source: { he: "מקור נתונים", en: "Data source" },
  noData: { he: "אין נתוני הערכה. הריצו scripts/run_evaluation.py", en: "No evaluation data. Run scripts/run_evaluation.py" },
  metric: { he: "מדד", en: "Metric" },
  segment: { he: "פלח", en: "Segment" },
  value: { he: "ערך", en: "Value" },
  ci: { he: "רווח סמך 95%", en: "95% CI" },
  n: { he: "מונה / מכנה", en: "Num / Den" },
  definition: { he: "הגדרה", en: "Definition" },
  scenarios: { he: "תרחישים", en: "Scenarios" },
  gtEvents: { he: "אירועי חניה (אמת)", en: "Ground-truth parking events" },
  suppressed: { he: "מועמדים חלשים שלא הוצגו", en: "Suppressed weak candidates" },
  notMeasurable: { he: "לא ניתן למדידה בנתונים אלה", en: "Not measurable on this data" },
  aggregatesOnly: { he: "תצוגה מצרפית בלבד — אין כאן מיקומי משתמשים.", en: "Aggregates only — no user locations are shown here." },
  providerApiNeeded: { he: "בריאות ספקים זמינה רק מול ה-API (הגדירו PARKTRACE_API_URL ו-PARKTRACE_ADMIN_TOKEN).",
                       en: "Provider health needs the API (set PARKTRACE_API_URL and PARKTRACE_ADMIN_TOKEN)." },
  status: { he: "מצב", en: "Status" },
  latency: { he: "השהיה (ms)", en: "Latency (ms)" },
  synthetic: { he: "סינתטי", en: "Synthetic" },
  distributions: { he: "התפלגויות שגיאה", en: "Error distributions" },
  calibration: { he: "כיול ציונים", en: "Score calibration" },
} as const;

export type Key = keyof typeof dict;
export function t(lang: Lang, k: Key): string { return dict[k][lang]; }
export function langFrom(sp: Record<string, string | string[] | undefined> | undefined): Lang {
  return sp?.lang === "en" ? "en" : "he";
}
