import Link from "next/link";
import { createCompositionRoot } from "../core/composition-root";
import { Section, StatusList } from "../features/StatusList";
export default function Home() {
  const adapters = createCompositionRoot();
  return (
    <>
      <h1>ホーム</h1>
      <Section title="医療費の確認">
        <p>架空の明細で、補填後の金額と集計対象を確認できます。</p>
        <Link className="primary" href="/expenses" prefetch={false}>
          医療費サンプルを開く
        </Link>
      </Section>
      <Section title="連携状況">
        <StatusList
          rows={[
            ["本人確認", adapters.identitySession.status],
            ["健康データの同期", adapters.wellnessSync.status],
            ["臨床文書", adapters.clinicalPipeline.status],
          ]}
        />
        {adapters.identitySession.status === "not_configured" && (
          <details>
            <summary>本人確認が利用できない理由</summary>
            <p>マイナンバーカードによる本人確認は、公的サービスへの利用登録と審査が必要なため、現在は準備中です。</p>
            <a href="/settings#identity-availability">設定で詳しく確認する</a>
          </details>
        )}
      </Section>
    </>
  );
}
