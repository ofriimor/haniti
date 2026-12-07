import Shell from "../Shell";
import { latestReport } from "@/lib/data";
import { langFrom, t } from "@/lib/i18n";

export const dynamic = "force-dynamic";

export default async function Failures({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const lang = langFrom(await searchParams);
  const { report } = await latestReport();
  if (!report) return <Shell lang={lang}><div className="card">{t(lang, "noData")}</div></Shell>;
  const byType = report.failures.reduce<Record<string, number>>((acc, f) => ({ ...acc, [f.type]: (acc[f.type] ?? 0) + 1 }), {});
  return (
    <Shell lang={lang}>
      <div className="banner" role="note" dir="auto">{report.banner}</div>
      <div className="grid">{Object.entries(byType).map(([k, v]) => (
        <div className="card kpi" key={k}><div className="label">{k}</div><div className="value ltr">{v}</div></div>))}
      </div>
      <h2>{t(lang, "failures")} ({report.failures.length})</h2>
      <table>
        <thead><tr><th>scenario</th><th>type</th><th>shown</th><th>truth</th></tr></thead>
        <tbody>{report.failures.map((f, i) => (
          <tr key={i}><td><code>{f.scenario}</code></td><td>{f.type}</td>
            <td className="num">{f.shown ? JSON.stringify(f.shown) : ""}</td><td className="num">{f.truth ? String(f.truth) : ""}</td></tr>))}
        </tbody>
      </table>
    </Shell>
  );
}
