import type { ReactNode } from "react";
const labels = {
  not_configured: "未設定",
  unavailable: "この端末では利用できません",
  disabled: "無効",
  available: "利用可能",
  enabled: "有効",
  signed_out: "ログアウト中",
  signed_in: "ログイン中",
  not_connected: "未接続",
  connected: "接続済み",
  not_determined: "未確認",
  granted: "許可されています",
  denied: "許可されていません",
  permission_denied: "許可されていません",
  error: "エラー",
  idle: "待機中",
  processing: "処理中",
  ready_for_review: "確認待ち",
};
export function StatusList({
  rows,
}: {
  rows: [string, keyof typeof labels][];
}) {
  return (
    <dl className="status-list">
      {rows.map(([name, status]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>{labels[status]}</dd>
        </div>
      ))}
    </dl>
  );
}
export function Section({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="card">
      <h2>{title}</h2>
      {children}
    </section>
  );
}
