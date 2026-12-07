import Shell from "../Shell";
import { providerHealth } from "@/lib/data";
import { langFrom, t } from "@/lib/i18n";

export const dynamic = "force-dynamic";

export default async function Providers({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const lang = langFrom(await searchParams);
  const rows = await providerHealth();
  return (
    <Shell lang={lang}>
      {!rows ? <div className="card">{t(lang, "providerApiNeeded")}</div> : (
        <table>
          <thead><tr><th>provider</th><th>{t(lang, "status")}</th><th>{t(lang, "latency")}</th><th>detail</th><th></th></tr></thead>
          <tbody>{rows.map((p) => (
            <tr key={p.provider_id}><td><code>{p.provider_id}</code></td><td><span className="pill">{p.status}</span></td>
              <td className="num">{p.latency_ms ?? "—"}</td><td className="muted">{p.detail}</td>
              <td>{p.is_synthetic ? <span className="pill">{t(lang, "synthetic")}</span> : null}</td></tr>))}
          </tbody>
        </table>
      )}
    </Shell>
  );
}
