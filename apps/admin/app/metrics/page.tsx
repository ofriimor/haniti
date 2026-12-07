import Shell from "../Shell";
import { latestReport } from "@/lib/data";
import { langFrom, t } from "@/lib/i18n";

export const dynamic = "force-dynamic";

export default async function Metrics({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const lang = langFrom(await searchParams);
  const { report } = await latestReport();
  if (!report) return <Shell lang={lang}><div className="card">{t(lang, "noData")}</div></Shell>;
  return (
    <Shell lang={lang}>
      <div className="banner" role="note" dir="auto">{report.banner}</div>
      <table>
        <thead><tr><th>{t(lang, "metric")}</th><th>{t(lang, "segment")}</th><th>{t(lang, "n")}</th><th>{t(lang, "value")}</th><th>{t(lang, "ci")}</th><th>{t(lang, "definition")}</th></tr></thead>
        <tbody>
          {report.metrics.map((m, i) => (
            <tr key={i}>
              <td><code>{m.name}</code></td><td><code>{m.segment}</code></td>
              <td className="num">{m.numerator}/{m.denominator}</td>
              <td className="num">{m.value ?? "—"}</td>
              <td className="num">{m.ci_low ?? "—"}–{m.ci_high ?? "—"}</td>
              <td className="muted">{m.definition}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Shell>
  );
}
