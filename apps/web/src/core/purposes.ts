// Engineering purposes shared with the native registries. These descriptions are for the portal preview.
export const purposes = {
  "purpose.identity.pairwise-session": {
    title: "本人確認とログイン",
    description:
      "公的な本人確認が利用可能になったときに、このアプリでログイン状態を管理するための用途です。",
  },
  "purpose.identity.individual-number-review": {
    title: "マイナンバーの取り扱い",
    description:
      "個人番号の利用目的は審査中です。このポータルに番号を入力する必要はありません。",
  },
  "purpose.health.measurements-display": {
    title: "健康測定値の表示",
    description:
      "端末で読み取りを許可した歩数や心拍数を、本人が確認するための用途です。Web版は端末の測定値を読み取りません。",
  },
  "purpose.clinical.document-review": {
    title: "臨床文書の確認",
    description:
      "取り込んだ文書を本人が確認するための用途です。現在、文書の取り込みは未設定です。",
  },
  "purpose.expenses.export-preview": {
    title: "医療費の集計と出力前の確認",
    description:
      "対象年の明細と集計額を出力前に確認するための用途です。現在は架空の明細を画面上で確認できます。",
  },
  "purpose.telemetry.non-pii-diagnostics": {
    title: "アプリの動作診断",
    description:
      "個人を特定しない診断情報で不具合を調べるための用途です。現在、診断情報の送信は無効です。",
  },
} as const;

export function purposeUrl(id: keyof typeof purposes) {
  return `/settings#${id}`;
}
