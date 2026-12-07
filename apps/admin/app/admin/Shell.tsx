import type { ReactNode } from "react";
import { t, type Lang } from "@/lib/i18n";

export default function Shell({ lang, children }: { lang: Lang; children: ReactNode }) {
  const q = lang === "en" ? "?lang=en" : "";
  return (
    <div dir={lang === "he" ? "rtl" : "ltr"} lang={lang}>
      <header>
        <strong>{t(lang, "title")}</strong>
        <a href="/">← {lang === "he" ? "לאפליקציה" : "App"}</a>
        <nav aria-label="main">
          <a href={`/admin${q}`}>{t(lang, "overview")}</a>
          <a href={`/admin/metrics${q}`}>{t(lang, "metrics")}</a>
          <a href={`/admin/failures${q}`}>{t(lang, "failures")}</a>
          <a href={`/admin/providers${q}`}>{t(lang, "providers")}</a>
        </nav>
        <span className="spacer" />
        <a href={lang === "he" ? "?lang=en" : "?"} hrefLang={lang === "he" ? "en" : "he"}>{lang === "he" ? "English" : "עברית"}</a>
      </header>
      <main>
        <p className="muted">{t(lang, "aggregatesOnly")}</p>
        {children}
      </main>
    </div>
  );
}
