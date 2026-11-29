import { ClinicalRehearsal } from "../../../features/ClinicalRehearsal";

export const metadata = { title: "データ削除のサンプル" };

export default function DataDeletionSample() {
  return (
    <>
      <h1>データ削除のサンプル</h1>
      <p className="intro">
        架空の所有者が確認した文書を1件用意しました。サンプルを削除して、閲覧できなくなるタイミングや、削除が中断したときの再試行を確認できます。
        実際のアカウントや文書には影響しません。再読み込みすると、新しいサンプルから始まります。
      </p>
      <ClinicalRehearsal entry="deletion" />
      <a href="/settings#data-deletion">設定のデータ削除に戻る</a>
    </>
  );
}
