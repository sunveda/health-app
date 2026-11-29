import { ClinicalRehearsal } from "../../../features/ClinicalRehearsal";

export const metadata = { title: "臨床文書のサンプル" };

export default function ClinicalSample() {
  return (
    <>
      <h1>臨床文書のサンプル</h1>
      <p className="intro">
        架空の利用者と1件の見本で、転送・隔離・確認・削除の流れを試せます。
        実際のファイルやアカウントは使いません。再読み込みすると最初から始まります。
      </p>
      <ClinicalRehearsal />
      <a href="/health">健康に戻る</a>
    </>
  );
}
