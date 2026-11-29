import { expenseCases } from "@health-app/expense-domain/synthetic-expense-cases";
import { ExpenseReview } from "../../features/ExpenseReview";
export const metadata = { title: "医療費サンプル" };
export default function Expenses() {
  return (
    <>
      <h1>医療費サンプル</h1>
      <p className="intro">
        架空の明細で、区分・支払額・補填額・記録の有無による集計の変化を確認できます。
      </p>
      <ExpenseReview cases={expenseCases} />
    </>
  );
}
