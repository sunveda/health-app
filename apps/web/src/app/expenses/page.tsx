import { expenseCases } from "@health-app/expense-domain/synthetic-expense-cases";
import { purposeUrl } from "../../core/purposes";
import { ExpenseReview } from "../../features/ExpenseReview";
export const metadata = { title: "医療費サンプル" };
export default function Expenses() {
  return (
    <>
      <h1>医療費サンプル</h1>
      <p className="intro">
        架空の明細で、区分・支払額・補填額・記録の有無による集計の変化を確認できます。
      </p>
      <p>
        <a href={purposeUrl("purpose.expenses.export-preview")}>
          医療費の利用目的を確認
        </a>
        （設定に移動すると、サンプルの編集内容はリセットされます。）
      </p>
      <ExpenseReview cases={expenseCases} />
    </>
  );
}
