import Shell from "./Shell";
import { latestReport, type Metric } from "@/lib/data";
import { langFrom, t } from "@/lib/i18n";

export const dynamic = "force-dynamic";

const pct = (v: number | null) => (v === null ? "—" : `${(v * 100).toFixed(1)}%`);

function Kpi({ m, label }: { m?: Metric; label: string }) {
  return (
    <div className="card kpi">
      <div className="label">{label}</div>
      <div className="value ltr">{m ? pct(m.value) : "—"}</div>
      <div className="sub ltr">{m ? `${m.numerator}/${m.denominator} · CI ${pct(m.ci_low)}–${pct(m.ci_high)}` : "n/a"}</div>
      {m?.value != null && <div className="bar" aria-hidden><span style={{ width: `${m.value * 100}%` }} /></div>}
    </div>
  );
}

export default async function Overview({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const lang = langFrom(await searchParams);
  const { report, origin } = await latestReport();
  if (!report) return <Shell lang={lang}><div className="card">{t(lang, "noData")}</div></Shell>;
  const get = (name: string, seg = "all") => report.metrics.find((m) => m.name === name && m.segment === seg);
  return (
    <Shell lang={lang}>
      <div className="banner" role="note" dir="auto">{report.banner}</div>
      <p className="muted">{t(lang, "source")}: <code>{origin}</code> · run <code>{report.run_id}</code> · <span className="pill">{report.data_kind}</span></p>
      <div className="grid">
        <Kpi label="Parking detection precision" m={get("parking_detection_precision")} />
        <Kpi label="Parking detection recall" m={get("parking_detection_recall")} />
        <Kpi label="Floor — end-to-end success" m={get("floor_success_end_to_end")} />
        <Kpi label="Floor — conditional accuracy" m={get("floor_accuracy_conditional")} />
        <Kpi label="Floor — coverage" m={get("floor_coverage")} />
        <Kpi label="Unsupported floor claims (target 0)" m={get("floor_unsupported_claims")} />
        <Kpi label="Zone — end-to-end success" m={get("zone_success_end_to_end")} />
        <Kpi label="Spot — end-to-end success" m={get("spot_success_end_to_end")} />
      </div>
      <h2>{t(lang, "distributions")}</h2>
      <table>
        <thead><tr><th>{t(lang, "metric")}</th><th>n</th><th>median</th><th>p90</th><th>median CI</th></tr></thead>
        <tbody>{report.distributions.map((d) => (
          <tr key={d.name}><td>{d.name}</td><td className="num">{d.n}</td><td className="num">{d.median ?? "—"} {d.unit}</td>
            <td className="num">{d.p90 ?? "—"} {d.unit}</td><td className="num">{d.median_ci[0] ?? "—"}–{d.median_ci[1] ?? "—"}</td></tr>))}
        </tbody>
      </table>
      <h2>{t(lang, "calibration")}</h2>
      <div className="grid">
        <div className="card kpi"><div className="label">Detection-score ECE</div><div className="value ltr">{report.calibration.detection.ece ?? "—"}</div><div className="sub">n={report.calibration.detection.n} · heuristic scores</div></div>
        <div className="card kpi"><div className="label">Floor-confidence ECE</div><div className="value ltr">{report.calibration.floor.ece ?? "—"}</div><div className="sub">n={report.calibration.floor.n}</div></div>
        <div className="card kpi"><div className="label">{t(lang, "scenarios")} / {t(lang, "gtEvents")}</div><div className="value ltr">{report.scenario_count} / {report.ground_truth_parking_events}</div><div className="sub">{t(lang, "suppressed")}: {report.suppressed_low_confidence_candidates}</div></div>
      </div>
      {report.not_measurable_on_this_data.length > 0 && (
        <p className="muted">{t(lang, "notMeasurable")}: <code>{report.not_measurable_on_this_data.join(", ")}</code></p>
      )}
    </Shell>
  );
}
