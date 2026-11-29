import { createCompositionRoot } from "../../core/composition-root";
import type { WellnessReadScope } from "../../core/adapters";
import { purposeUrl } from "../../core/purposes";
import { Section, StatusList } from "../../features/StatusList";
export const metadata = { title: "健康" };
const scopeNames: Record<WellnessReadScope, string> = {
  steps: "歩数",
  heartRate: "心拍数",
};

export default function Health() {
  const adapters = createCompositionRoot();
  const snapshot = adapters.healthDataSource.capabilitySnapshot();
  return (
    <>
      <h1>健康</h1>
      <Section title="健康データ">
        <p>
          歩数や心拍数の端末連携はモバイルアプリ向けです。Web版では端末の読み取り許可を求めません。
        </p>
        <StatusList
          rows={[
            ["端末の健康データ", snapshot.availability],
            ["読み取り許可", snapshot.permissionState],
            ["同期機能", adapters.wellnessSync.featureFlag],
            ["同期の状態", adapters.wellnessSync.status],
          ]}
        />
        <dl className="status-list">
          <div>
            <dt>読み取りが許可された項目</dt>
            <dd>
              {snapshot.grantedReadScopes
                .map((scope) => scopeNames[scope])
                .join("、") || "なし"}
            </dd>
          </div>
        </dl>
        <a href={purposeUrl("purpose.health.measurements-display")}>
          健康測定値の利用目的を確認
        </a>
      </Section>
      <Section title="臨床文書">
        <StatusList
          rows={[["文書の取り込み", adapters.clinicalPipeline.status]]}
        />
        <p>
          <a href="/health/clinical-sample">架空の文書で確認と削除を試す</a>
        </p>
        <a href={purposeUrl("purpose.clinical.document-review")}>
          臨床文書の利用目的を確認
        </a>
      </Section>
    </>
  );
}
