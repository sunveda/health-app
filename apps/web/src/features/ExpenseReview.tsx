"use client";

import { useEffect, useId, useReducer, useRef, useState } from "react";
import { FixtureSelect } from "./FixtureSelect";
import {
  evaluateSyntheticPreview,
  syntheticExpenseRulesVersion,
} from "@health-app/expense-domain/synthetic-expense-preview";
import type { NamedExpenseCase } from "@health-app/expense-domain/synthetic-expense-cases";
import labels from "@health-app/expense-domain/synthetic-labels-ja.json";
import {
  changedLines,
  wholeYen,
  updateReview,
  type ReviewAction,
} from "./review-model.mts";

const yen = new Intl.NumberFormat("ja-JP", {
  style: "currency",
  currency: "JPY",
});
// WebKit can return U+00A5 where the server renders U+FFE5. Keep the
// currency symbol identical during hydration and after edits.
function formatYen(value: number): string {
  return yen.format(value).replace("¥", "￥");
}

const destination = "このブラウザの画面";
const notice =
  "架空の明細と仮の判定ルールを使った操作例です。税務申告には使用できません。";

const errors = {
  category: "一覧から区分を選んでください。",
  amount:
    "支払額と補填額は、−9,007,199,254,740,991円から9,007,199,254,740,991円までの整数を区切り記号なしで入力してください。",
  subtotal:
    "合計が計算できる範囲を超えています。明細の金額を確認してください。",
};

const correctionTargets = {
  negative_amount: { control: "amount", action: "金額を確認" },
  over_reimbursed: { control: "amount", action: "補填額を確認" },
  unknown_category: { control: "category", action: "区分を確認" },
  undocumented: { control: "document", action: "記録を確認" },
} as const;

function ExpenseLineEditor({
  line,
  error,
  onApply,
  onCancel,
}: {
  line?: NamedExpenseCase["lines"][number];
  error?: keyof typeof errors;
  onApply: (
    action: Extract<ReviewAction, { type: "applyAmounts" | "createLine" }>,
  ) => void;
  onCancel: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const title = useId();
  const message = useId();
  const [category, setCategory] = useState("unspecified_fixture_bucket");
  const [paid, setPaid] = useState(String(line?.amountJpy ?? ""));
  const [reimbursed, setReimbursed] = useState(
    String(line?.reimbursedJpy ?? 0),
  );
  const [attempt, submitted] = useReducer((count: number) => count + 1, 0);
  const invalidPaid = error === "amount" && wholeYen(paid) === null;
  const invalidReimbursed = error === "amount" && wholeYen(reimbursed) === null;
  useEffect(() => {
    const node = dialog.current;
    node?.showModal();
    return () => node?.close();
  }, []);
  // Wait for the description to be mounted. Refocus on every failed submit,
  // including an unchanged error, but never move focus while typing.
  useEffect(() => {
    if (!attempt) return;
    const field = dialog.current?.querySelector<HTMLInputElement>(
      'input[aria-invalid="true"]',
    );
    field?.focus({ preventScroll: true });
    field?.scrollIntoView({ block: "center" });
  }, [attempt]);
  return (
    <dialog
      ref={dialog}
      className="expense-editor"
      aria-labelledby={title}
      onCancel={(event) => {
        event.preventDefault();
        onCancel();
      }}
    >
      <h2 id={title}>{line ? "サンプルの金額を編集" : "サンプル明細を追加"}</h2>
      {line ? <p>{line.id}</p> : <p>架空の金額を入力してください。</p>}
      <form
        onSubmit={(event) => {
          event.preventDefault();
          const data = new FormData(event.currentTarget);
          submitted();
          const amounts = { paid, reimbursed };
          onApply(
            line
              ? { type: "applyAmounts", ...amounts }
              : {
                  type: "createLine",
                  ...amounts,
                  category: String(data.get("category")),
                  documented: data.has("documented"),
                },
          );
        }}
      >
        <label className="amount-input">
          支払額（円）
          <input
            name="paid"
            autoComplete="off"
            inputMode="numeric"
            value={paid}
            onChange={(event) => setPaid(event.target.value)}
            aria-invalid={invalidPaid || undefined}
            aria-describedby={invalidPaid ? message : undefined}
          />
          {invalidPaid && (
            <span className="amount-hint" aria-hidden="true">
              整数・範囲を確認
            </span>
          )}
        </label>
        <label className="amount-input">
          補填額（円）
          <input
            name="reimbursed"
            autoComplete="off"
            inputMode="numeric"
            value={reimbursed}
            onChange={(event) => setReimbursed(event.target.value)}
            aria-invalid={invalidReimbursed || undefined}
            aria-describedby={invalidReimbursed ? message : undefined}
          />
          {invalidReimbursed && (
            <span className="amount-hint" aria-hidden="true">
              整数・範囲を確認
            </span>
          )}
        </label>
        {!line && (
          <>
            <FixtureSelect
              label="サンプルの区分"
              name="category"
              options={categories}
              value={category}
              onChange={(event) => setCategory(event.target.value)}
            />
            <label className="check">
              <input type="checkbox" name="documented" />
              サンプルの記録あり
            </label>
          </>
        )}
        {error && (error !== "amount" || invalidPaid || invalidReimbursed) && (
          <p role="alert" id={message}>
            {errors[error]}
          </p>
        )}
        <button type="submit" className="primary">
          {line ? "金額を反映" : "明細を追加"}
        </button>{" "}
        <button type="button" className="secondary" onClick={onCancel}>
          キャンセル
        </button>
      </form>
    </dialog>
  );
}

const categories = Object.entries(labels.category);

export function ExpenseReview({
  cases,
}: {
  cases: readonly NamedExpenseCase[];
}) {
  const [caseId, setCaseId] = useState(cases[0].id);
  const resetNote = useId();
  const [visit, setVisit] = useState(0);
  // A restored browser page must start a fresh review, including after Back.
  useEffect(() => {
    const reset = (event: PageTransitionEvent) => {
      if (event.persisted) setVisit((v) => v + 1);
    };
    window.addEventListener("pageshow", reset);
    return () => window.removeEventListener("pageshow", reset);
  }, []);
  const selected = cases.find((item) => item.id === caseId) ?? cases[0];
  const years = [...new Set(cases.map((item) => item.taxYear))].sort(
    (a, b) => a - b,
  );
  const annualCases = cases.filter((item) => item.taxYear === selected.taxYear);
  return (
    <>
      <label className="case-select">
        対象年
        <select
          autoComplete="off"
          aria-describedby={resetNote}
          value={selected.taxYear}
          onChange={(event) => {
            const first = cases.find(
              (item) => item.taxYear === Number(event.target.value),
            );
            if (first) setCaseId(first.id);
          }}
        >
          {years.map((year) => (
            <option key={year} value={year}>
              {year}年分
            </option>
          ))}
        </select>
      </label>
      <FixtureSelect
        label="サンプルを選択"
        options={annualCases.map((item) => [item.id, item.titleJa])}
        aria-describedby={resetNote}
        value={selected.id}
        onChange={(event) => setCaseId(event.target.value)}
      />
      <p id={resetNote}>
        対象年やサンプルを切り替えると、編集内容はリセットされます。
      </p>
      <CaseReview key={selected.id + visit} original={selected} />
    </>
  );
}

type Preview = ReturnType<typeof evaluateSyntheticPreview>;

function previewAmount(preview: Preview) {
  const label =
    preview.calculationStatus === "review_required"
      ? "暫定小計"
      : preview.calculationStatus === "not_available"
        ? labels.status.not_available
        : "集計額";
  return label + " " + formatYen(preview.eligibleAmountJpy);
}

function contribution(line?: Preview["lines"][number]) {
  if (!line) return "明細なし";
  const reason = line.reviewReason
    ? "（" + labels.reason[line.reviewReason] + "）"
    : "";
  return (
    labels.disposition[line.disposition] +
    reason +
    " " +
    formatYen(line.eligibleAmountJpy)
  );
}

function SampleChanges({
  original,
  current,
  changes,
  disabled,
  onRestore,
  onReset,
}: {
  onReset: () => void;
  original: NamedExpenseCase;
  current: Preview;
  changes: ReturnType<typeof changedLines>;
  disabled: boolean;
  onRestore: (id: string, type: "restoreLine" | "restoreRemoved") => void;
}) {
  const confirmReset = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const prompt = useId();
  const consequence = useId();
  function keepChanges() {
    confirmReset.current?.close();
    trigger.current?.focus();
  }
  if (!changes.length) return null;
  const initial = evaluateSyntheticPreview(original);
  const delta = current.eligibleAmountJpy - initial.eligibleAmountJpy;
  const entries = (preview: Preview) =>
    new Map(preview.lines.map((line) => [line.lineId, line]));
  const fromLines = entries(initial);
  const toLines = entries(current);
  const categoryName = (key: string) =>
    Object.hasOwn(labels.category, key)
      ? labels.category[key as keyof typeof labels.category]
      : labels.category.unspecified_fixture_bucket;
  return (
    <details className="card sample-changes">
      <summary>元のサンプルからの変更（{changes.length}件）</summary>
      <p>
        元の内容から現在の内容への変更を示します。集計額が変わらない場合も表示します。
        削除した明細を復元すると、編集前のサンプルの値に戻ります。
      </p>
      <dl className="values sample-totals">
        <div>
          <dt>元のサンプル</dt>
          <dd>{previewAmount(initial)}</dd>
        </div>
        <div>
          <dt>変更後</dt>
          <dd>{previewAmount(current)}</dd>
        </div>
        <div>
          <dt>差額</dt>
          <dd>
            {delta === 0
              ? "変化なし"
              : formatYen(Math.abs(delta)) + (delta > 0 ? " 増加" : " 減少")}
          </dd>
        </div>
      </dl>
      <button
        className="secondary"
        type="button"
        ref={trigger}
        disabled={disabled}
        onClick={() => confirmReset.current?.showModal()}
      >
        すべての変更を取り消す
      </button>
      <dialog
        className="sample-reset"
        ref={confirmReset}
        aria-labelledby={prompt}
        aria-describedby={consequence}
        onCancel={(event) => {
          event.preventDefault();
          keepChanges();
        }}
      >
        <h2 id={prompt}>元のサンプルに戻しますか？</h2>
        <p id={consequence}>
          明細の変更{changes.length}件と確認状態をリセットします。
        </p>
        <button type="button" className="secondary" onClick={keepChanges}>
          編集を続ける
        </button>
        <button
          type="button"
          className="primary"
          onClick={() => {
            confirmReset.current?.close();
            onReset();
          }}
        >
          元のサンプルに戻す
        </button>
      </dialog>
      <ul>
        {changes.map(({ id, before, after }) => {
          const fromAmount = contribution(fromLines.get(id));
          const toAmount = contribution(toLines.get(id));
          const restoreLabel = after
            ? "元の明細に戻す"
            : "元のサンプルから復元";
          const fields = [
            [
              "支払額",
              before && formatYen(before.amountJpy),
              after && formatYen(after.amountJpy),
            ],
            [
              "補填額",
              before && formatYen(before.reimbursedJpy),
              after && formatYen(after.reimbursedJpy),
            ],
            [
              "区分",
              before && categoryName(before.category),
              after && categoryName(after.category),
            ],
            [
              "記録",
              before && (before.documented ? "あり" : "なし"),
              after && (after.documented ? "あり" : "なし"),
            ],
          ];
          return (
            <li key={id}>
              <strong>
                {!before ? "追加" : !after ? "削除" : "変更"} · {id}
              </strong>
              <dl className="values">
                {fields.map(
                  ([label, from, to]) =>
                    from !== to && (
                      <div key={label}>
                        <dt>{label}</dt>
                        <dd>
                          {from && to ? `${from} から ${to} へ` : (from ?? to)}
                        </dd>
                      </div>
                    ),
                )}
                <div>
                  <dt>集計への反映</dt>
                  <dd>
                    {fromAmount === toAmount
                      ? fromAmount + "（変化なし）"
                      : fromAmount + " から " + toAmount + " へ"}
                  </dd>
                </div>
              </dl>
              {before && (
                <button
                  type="button"
                  className="secondary"
                  aria-label={`${restoreLabel}（${id}）`}
                  disabled={disabled}
                  onClick={() =>
                    onRestore(id, after ? "restoreLine" : "restoreRemoved")
                  }
                >
                  {restoreLabel}
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </details>
  );
}

function CaseReview({ original }: { original: NamedExpenseCase }) {
  const [state, dispatch] = useReducer(updateReview, {
    scenario: original,
    step: "review",
  });
  const dialog = useRef<HTMLDialogElement>(null);
  const previewTitle = useRef<HTMLHeadingElement>(null);
  const acknowledgement = useRef<HTMLInputElement>(null);
  const editTrigger = useRef<HTMLButtonElement | null>(null);
  const titleId = useId();
  const summaryId = useId();
  const removalId = useId();
  const linePrefix = useId();
  const focusAfterChange = useRef<string | null>(null);
  useEffect(() => {
    if (focusAfterChange.current) {
      if (!state.error)
        document.getElementById(focusAfterChange.current)?.focus();
      focusAfterChange.current = null;
    }
  });
  const removed = state.removed;
  const preview = evaluateSyntheticPreview(state.scenario);
  const ready = preview.calculationStatus === "ready_for_export";
  const provisional = preview.calculationStatus === "review_required";
  useEffect(() => {
    const node = dialog.current;
    if (state.step !== "preview" || !node || node.open) return;
    node.showModal();
    // The close button is the only tab stop. Its default focus can scroll
    // the entire review out of sight, especially at large text sizes.
    previewTitle.current?.focus({ preventScroll: true });
    node.scrollTop = 0;
  }, [state.step]);
  useEffect(() => {
    if (!state.editor && editTrigger.current) {
      editTrigger.current.focus();
      editTrigger.current = null;
    }
  }, [state.editor]);
  function closePreview() {
    dialog.current?.close();
    dispatch({ type: "cancel" });
    acknowledgement.current?.focus();
  }
  const editor = state.editor;
  const editing =
    editor?.kind === "amounts"
      ? state.scenario.lines.find((line) => line.id === editor.id)
      : undefined;
  const unresolved = preview.lines.flatMap(({ lineId, reviewReason }) =>
    reviewReason ? [{ lineId, ...correctionTargets[reviewReason] }] : [],
  );
  const included = preview.lines.filter(
    (line) => line.disposition === "included",
  );
  return (
    <>
      <section
        id={summaryId}
        tabIndex={-1}
        className="summary"
        aria-label="集計結果"
      >
        <span>{preview.taxYear}年分</span>
        <h2>{original.titleJa}</h2>
        <div aria-live="polite" aria-atomic="true">
          <div className="amount-label">
            {provisional ? "暫定小計" : "集計額"}
          </div>
          <strong className="amount">
            {formatYen(preview.eligibleAmountJpy)}
          </strong>
          <p className="summary-status">
            {labels.status[preview.calculationStatus]}
          </p>
        </div>
        {unresolved.length > 0 && (
          <ul className="corrections" aria-label="要確認の明細">
            {unresolved.map(({ lineId, control, action }) => (
              <li key={lineId}>
                <button
                  type="button"
                  onClick={() =>
                    document
                      .getElementById(linePrefix + lineId + control)
                      ?.focus()
                  }
                >
                  {lineId} の{action}
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
      <SampleChanges
        original={original}
        current={preview}
        changes={changedLines(original.lines, state.scenario.lines)}
        disabled={!!editor || state.step === "preview"}
        onReset={() => {
          focusAfterChange.current = summaryId;
          dispatch({ type: "resetSample" });
        }}
        onRestore={(id, type) => {
          focusAfterChange.current = `${linePrefix}${id}category`;
          dispatch({ type, id });
        }}
      />
      <section className="card">
        <h2>明細</h2>
        {preview.lines.length === 0 && (
          <p>このサンプルには明細がありません。</p>
        )}
        {preview.lines.map((line, i) => (
          <article className="line" key={line.lineId}>
            <h3>{line.lineId}</h3>
            <p id={linePrefix + line.lineId + "reason"}>
              {labels.disposition[line.disposition]}
              {line.reviewReason && ` · ${labels.reason[line.reviewReason]}`}
            </p>
            <dl className="values">
              <div>
                <dt>支払額</dt>
                <dd>{formatYen(line.amountJpy)}</dd>
              </div>
              <div>
                <dt>補填額</dt>
                <dd>{formatYen(line.reimbursedJpy)}</dd>
              </div>
              <div>
                <dt>集計対象額</dt>
                <dd>{formatYen(line.eligibleAmountJpy)}</dd>
              </div>
            </dl>
            <FixtureSelect
              label="サンプルの区分"
              options={categories}
              id={linePrefix + line.lineId + "category"}
              aria-describedby={linePrefix + line.lineId + "reason"}
              aria-label={`サンプルの区分（${line.lineId}）`}
              value={
                Object.hasOwn(labels.category, state.scenario.lines[i].category)
                  ? state.scenario.lines[i].category
                  : "unspecified_fixture_bucket"
              }
              onChange={(event) =>
                dispatch({
                  type: "category",
                  id: line.lineId,
                  category: event.target.value,
                })
              }
            />
            <button
              className="secondary"
              type="button"
              id={linePrefix + line.lineId + "amount"}
              aria-describedby={linePrefix + line.lineId + "reason"}
              aria-label={`金額を編集（${line.lineId}）`}
              onClick={(event) => {
                editTrigger.current = event.currentTarget;
                dispatch({ type: "editAmounts", id: line.lineId });
              }}
            >
              金額を編集
            </button>{" "}
            <button
              className="secondary"
              type="button"
              id={removalId + line.lineId}
              aria-label={`明細を取り除く（${line.lineId}）`}
              onClick={() => {
                focusAfterChange.current = removalId;
                dispatch({ type: "removeLine", id: line.lineId });
              }}
            >
              明細を取り除く
            </button>
            <label className="check">
              <input
                type="checkbox"
                autoComplete="off"
                id={linePrefix + line.lineId + "document"}
                aria-describedby={linePrefix + line.lineId + "reason"}
                aria-label={`サンプルの記録あり（${line.lineId}）`}
                checked={state.scenario.lines[i].documented}
                onChange={(e) =>
                  dispatch({
                    type: "document",
                    id: line.lineId,
                    documented: e.target.checked,
                  })
                }
              />
              サンプルの記録あり
            </label>
          </article>
        ))}
        <button
          type="button"
          className="secondary"
          onClick={(event) => {
            editTrigger.current = event.currentTarget;
            dispatch({ type: "addLine" });
          }}
        >
          サンプル明細を追加
        </button>
        {removed && (
          <p>
            {removed.line.id} を取り除きました。{" "}
            <button
              id={removalId}
              type="button"
              className="secondary"
              aria-label={`取り消して明細を戻す（${removed.line.id}）`}
              onClick={() => {
                focusAfterChange.current = removalId + removed.line.id;
                dispatch({ type: "undoRemove" });
              }}
            >
              取り消して明細を戻す
            </button>
          </p>
        )}
      </section>
      {!editor && state.error && <p role="alert">{errors[state.error]}</p>}
      {editor && (
        <ExpenseLineEditor
          line={editing}
          error={state.error}
          onApply={dispatch}
          onCancel={() => dispatch({ type: "cancel" })}
        />
      )}
      <section className="card">
        <h2>出力プレビュー</h2>
        <p>{notice}</p>
        <dl className="status-list">
          <div>
            <dt>判定ルール</dt>
            <dd>{syntheticExpenseRulesVersion}</dd>
          </div>
          <div>
            <dt>表示先</dt>
            <dd>{destination}</dd>
          </div>
        </dl>
        {ready && (
          <>
            <label className="check">
              <input
                ref={acknowledgement}
                type="checkbox"
                autoComplete="off"
                checked={state.step !== "review"}
                onChange={(e) =>
                  dispatch({
                    type: e.target.checked ? "acknowledge" : "cancel",
                  })
                }
              />
              注意事項を理解しました
            </label>
            <button
              type="button"
              className="primary"
              disabled={state.step !== "acknowledged"}
              onClick={() => dispatch({ type: "open" })}
            >
              出力プレビューを表示
            </button>
          </>
        )}
      </section>
      <dialog
        ref={dialog}
        aria-labelledby={titleId}
        onCancel={(event) => {
          event.preventDefault();
          closePreview();
        }}
      >
        <h2 id={titleId} ref={previewTitle} tabIndex={-1}>
          出力プレビュー（見本）
        </h2>
        {state.step === "preview" && (
          <>
            <p>
              {original.titleJa} · {preview.taxYear}年分
            </p>
            <p className="dialog-total">
              集計額　{formatYen(preview.eligibleAmountJpy)}
            </p>
            <ul>
              {included.map((line) => (
                <li key={line.lineId}>
                  {line.lineId}　{formatYen(line.eligibleAmountJpy)}
                </li>
              ))}
            </ul>
            <p>
              判定ルール　{syntheticExpenseRulesVersion}
              <br />
              表示先　{destination}
            </p>
            <p>{notice}</p>
          </>
        )}
        <button className="primary" type="button" onClick={closePreview}>
          プレビューを閉じる
        </button>
      </dialog>
    </>
  );
}
