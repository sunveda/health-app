import { expect, test } from "@playwright/test";
import catalog from "../../../packages/domain/native-samples/expense-review-samples.json" with { type: "json" };

const amount = new Intl.NumberFormat("ja-JP", {
  style: "currency",
  currency: "JPY",
});

for (const sample of catalog.cases) {
  test(`shows the shared expense fixture ${sample.caseId}`, async ({
    page,
  }) => {
    await page.goto("/expenses");
    await page.getByLabel("対象年").selectOption(String(sample.taxYear));
    await page
      .getByRole("combobox", { name: "サンプルを選択", exact: true })
      .selectOption(sample.caseId);

    const summary = page.getByRole("region", { name: "集計結果" });
    await expect(summary.getByRole("heading")).toHaveText(sample.titleJa);
    await expect(
      summary.getByText(`${sample.taxYear}年分`, { exact: true }),
    ).toBeVisible();
    await expect(
      summary.getByText(sample.statusJa, { exact: true }),
    ).toBeVisible();
    await expect(
      summary.getByText(amount.format(sample.eligibleAmountJpy), {
        exact: true,
      }),
    ).toBeVisible();
    await expect(
      summary.getByText(
        sample.calculationStatus === "review_required" ? "暫定小計" : "集計額",
        { exact: true },
      ),
    ).toBeVisible();

    const articles = page.getByRole("article");
    await expect(articles).toHaveCount(sample.lines.length);
    for (const line of sample.lines) {
      const article = articles.filter({
        has: page.getByRole("heading", { name: line.lineId, exact: true }),
      });
      await expect(article.locator("p")).toHaveText(
        [line.dispositionJa, line.reasonJa].filter(Boolean).join(" · "),
      );
      await expect(article.locator("dt")).toHaveText([
        "支払額",
        "補填額",
        "集計対象額",
      ]);
      await expect(article.locator("dd")).toHaveText(
        [line.amountJpy, line.reimbursedJpy, line.eligibleAmountJpy].map(
          (value) => amount.format(value),
        ),
      );
    }
    await expect(
      page.getByText("このサンプルには明細がありません。"),
    ).toHaveCount(sample.lines.length ? 0 : 1);
    const acknowledgement = page.getByRole("checkbox", {
      name: "注意事項を理解しました",
    });
    const open = page.getByRole("button", { name: "出力プレビューを表示" });
    if (sample.calculationStatus !== "ready_for_export") {
      await expect(acknowledgement).toHaveCount(0);
      await expect(open).toHaveCount(0);
      return;
    }
    await expect(open).toBeDisabled();
    await acknowledgement.check();
    await open.click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toContainText(catalog.rulesVersion);
    await expect(dialog).toContainText("このブラウザの画面");
    await expect(dialog.getByRole("listitem")).toHaveText(
      sample.lines
        .filter((line) => line.disposition === "included")
        .map(
          (line) => `${line.lineId}　${amount.format(line.eligibleAmountJpy)}`,
        ),
    );
    await dialog.getByRole("button", { name: "プレビューを閉じる" }).click();
    await expect(acknowledgement).not.toBeChecked();
    await expect(open).toBeDisabled();
  });
}
