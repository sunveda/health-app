import { createCompositionRoot } from "../../core/composition-root";
import { purposes } from "../../core/purposes";
import { Section, StatusList } from "../../features/StatusList";
export const metadata = { title: "設定" };
export default function Settings() {
  const adapters = createCompositionRoot();
  return (
    <>
      <h1>設定</h1>
      <Section title="本人確認">
        <StatusList
          rows={[
            ["ログイン", adapters.identitySession.status],
            ["カードの読み取り", adapters.nfcCapability.status],
          ]}
        />
      </Section>
      <Section title="プライバシー">
        <StatusList
          rows={[
            ["同意の記録", adapters.consentStore.status],
            ["クラッシュレポート", adapters.crashReporter.status],
            ["利用状況の送信", adapters.telemetryPolicy.status],
          ]}
        />
      </Section>
      <Section title="データの利用目的">
        <p>
          各機能で予定している用途を確認できます。この一覧を開いても同意は記録されません。
        </p>
        {Object.entries(purposes).map(([id, purpose]) => (
          <div className="line" key={id}>
            <h3 id={id} tabIndex={-1}>
              {purpose.title}
            </h3>
            <p>{purpose.description}</p>
            <small>
              目的ID <code lang="en">{id}</code>
            </small>
          </div>
        ))}
      </Section>
    </>
  );
}
