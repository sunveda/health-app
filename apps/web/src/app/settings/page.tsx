import { createCompositionRoot } from "../../core/composition-root";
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
    </>
  );
}
