"use client";

import { useEffect, useReducer, useRef } from "react";
import {
  clinicalActions,
  initialClinicalState,
  updateClinicalRehearsal,
  type Viewer,
} from "./clinical-rehearsal.mts";

const stages = {
  empty: "サンプルは未開始です。",
  transferring: "架空の文書を転送中です。",
  transferInterrupted:
    "転送が中断されました。転送の許可が有効な間は、同じ文書で再開できます。",
  transferExpired:
    "転送の許可期限が過ぎました。この転送は再開も完了もできません。残ったサンプルを削除できます。",
  receiptLost:
    "転送完了の応答を受け取れませんでした。同じ文書で完了を再試行できます。",
  receiptExpired:
    "転送完了の応答を受け取れないまま、転送の許可期限が過ぎました。文書の現在の状態を確認できます。",
  quarantined: "隔離中です。検査が完了するまで開けません。",
  ready: "検査が完了しました。所有者が確認できます。",
  reviewing: "サンプル文書を確認中です。",
  reviewed: "この版は確認済みです。",
  readingReviewed: "確認済みの版を閲覧中です。",
  rejected:
    "文書を受け付けられませんでした。閲覧はできません。削除処理を待っています。",
  expired: "保管期限が過ぎたため、閲覧を停止しました。削除処理中です。",
  lateScanIgnored:
    "遅れて届いた検査結果は反映されません。引き続き閲覧を停止し、削除処理中です。",
  deleting: "閲覧を停止しました。削除処理中です。",
  cleanupFailed:
    "削除は完了していません。閲覧を停止したまま、削除を再試行できます。",
  removed: "サンプルの削除が完了しました。",
};

const labels = {
  start: "架空の文書を隔離する",
  beginTransfer: "架空の文書の転送を試す",
  dropConnection: "転送の中断を試す",
  resumeTransfer: "同じ文書の転送を再開する",
  finishTransfer: "転送を完了する",
  loseReceipt: "完了時に応答が途切れる場合を試す",
  retryFinalize: "同じ文書で完了を再試行する",
  expireGrant: "転送の許可期限を過ぎた場合を試す",
  checkStatus: "文書の現在の状態を確認する",
  sizeMismatch: "文書のサイズが一致しない場合を試す",
  clean: "検査成功を試す",
  reject: "検査による拒否を試す",
  scanError: "検査エラーを試す",
  open: "サンプル文書を開く",
  close: "文書を閉じる",
  confirm: "この版を確認済みにする",
  expire: "保管期限の経過を試す",
  deliverLateScan: "遅れて届いた検査成功の結果を試す",
  delete: "サンプルを削除する",
  interrupt: "削除の中断を試す",
  cleanup: "削除処理を完了する",
};

export function ClinicalRehearsal({
  entry = "quarantine",
}: {
  entry?: "quarantine" | "deletion";
}) {
  const [state, dispatch] = useReducer(
    updateClinicalRehearsal,
    entry === "deletion"
      ? { ...initialClinicalState, stage: "reviewed", quarantineWrites: 1 }
      : initialClinicalState,
  );
  const nextActions = useRef<HTMLFieldSetElement>(null);
  const moveFocus = useRef(false);
  useEffect(() => {
    // Keep keyboard focus in the exercise when the action button disappears.
    if (moveFocus.current) {
      nextActions.current?.focus();
      moveFocus.current = false;
    }
  });

  const owner = state.viewer === "owner";
  return (
    <section className="card" aria-labelledby="sample-heading">
      <h2 id="sample-heading">文書の確認と削除を試す</h2>
      <label className="case-select">
        サンプルの利用者
        <select
          autoComplete="off"
          value={state.viewer}
          onChange={(event) =>
            dispatch({ switchTo: event.target.value as Viewer })
          }
        >
          <option value="owner">架空の所有者 A</option>
          <option value="other">別の架空の利用者 B</option>
          <option value="signedOut">ログアウト状態</option>
        </select>
      </label>
      <p role="status">
        {owner
          ? stages[state.stage]
          : state.viewer === "other"
            ? "この利用者が確認できる文書はありません。"
            : "ログアウト中です。"}
        {owner &&
          state.stage === "quarantined" &&
          ` 隔離した回数：${state.quarantineWrites}回。`}
      </p>
      {owner &&
        (state.stage === "reviewing" || state.stage === "readingReviewed") && (
          <dl className="status-list">
            <div>
              <dt>サンプル文書</dt>
              <dd>見本 A</dd>
            </div>
            <div>
              <dt>確認する版</dt>
              <dd>第1版</dd>
            </div>
          </dl>
        )}
      {owner && (
        <fieldset
          className="clinical-actions"
          ref={nextActions}
          tabIndex={-1}
          aria-label="次の操作"
        >
          {clinicalActions(state).map((action) => (
            <button
              type="button"
              className="secondary"
              key={action}
              onClick={() => {
                moveFocus.current = true;
                dispatch(action);
              }}
            >
              {action === "cleanup" && state.stage === "cleanupFailed"
                ? "削除を再試行する"
                : labels[action]}
            </button>
          ))}
          {state.stage === "removed" && (
            <a
              href={
                entry === "deletion"
                  ? "/settings/data-deletion"
                  : "/health/clinical-sample"
              }
            >
              新しいサンプルでやり直す
            </a>
          )}
        </fieldset>
      )}
    </section>
  );
}
