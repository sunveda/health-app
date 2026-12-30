import { expect, test } from "@playwright/test";

for (const stage of ["editor", "undo", "preview"] as const) {
  test(`restoring a cached expense page discards the ${stage} and requires fresh review`, async ({
    page, baseURL,
  }) => {
    const unexpected: string[] = [];
    page.on("pageerror", () => unexpected.push("page error"));
    page.on("download", () => unexpected.push("download"));
    page.on("filechooser", () => unexpected.push("file chooser"));
    await page.route("**/*", (route) => {
      const request = route.request();
      const url = new URL(request.url());
      if (url.origin !== baseURL || request.method() !== "GET" || url.pathname.startsWith("/api/")) {
        unexpected.push("unexpected request");
        return route.abort();
      }
      return route.continue();
    });
    await page.goto("/expenses");
    const samples = page.getByRole("combobox", { name: "サンプルを選択", exact: true });
    const sample = "SYNTH-CASE-mixed-documented-and-review";
    await samples.selectOption(sample);
    const line = "SYNTH-LINE-005";
    const recorded = page.getByRole("checkbox", {name: `サンプルの記録あり（${line}）`});
    const undo = page.getByRole("button", { name: /取り消して明細を戻す/ });
    const ack = page.getByRole("checkbox", { name: "注意事項を理解しました" });
    const open = page.getByRole("button", { name: "出力プレビューを表示" });
    const summary = page.getByRole("region", { name: "集計結果" });
    const dialog = page.getByRole("dialog");
    await recorded.check();
    await expect(summary).toContainText("15,000");
    await ack.check();
    if (stage === "editor") {
      await page.getByRole("button", { name: "金額を編集" }).first().click();
      await page.getByLabel("支払額（円）").fill("18765");
      await expect(dialog).toBeVisible();
    } else if (stage === "undo") {
      await page.getByRole("button", { name: `明細を取り除く（${line}）` }).click();
      await expect(undo).toBeFocused();
      await ack.check();
    } else {
      await open.click();
      await expect(dialog).toContainText("15,000");
    }

    // A synthetic transition exercises the restore handler on both engines
    // even when the browser would evict this document from its cache.
    await page.evaluate(() => {
      for (const type of ["pagehide", "pageshow"]) {
        window.dispatchEvent(new PageTransitionEvent(type, { persisted: true }));
      }
    });
    await expect(dialog).toHaveCount(0);
    await expect(undo).toHaveCount(0);
    await expect(samples).toHaveValue(sample);
    await expect(summary).toContainText("暫定小計");
    await expect(summary).toContainText("6,000");
    await expect(page.getByRole("article").getByRole("heading")).toHaveText(["SYNTH-LINE-004", line]);
    await expect(recorded).not.toBeChecked();
    await expect(ack).toHaveCount(0);
    await expect(open).toHaveCount(0);

    if (stage === "editor") {
      await page.getByRole("button", { name: "金額を編集" }).first().click();
      await expect(page.getByLabel("支払額（円）")).not.toHaveValue("18765");
      await page.getByRole("button", {name:"キャンセル"}).click();
    }
    await recorded.check();
    await expect(ack).not.toBeChecked();
    await expect(open).toBeDisabled();
    await ack.check();
    await open.click();
    await expect(dialog).toContainText("15,000");
    await expect(dialog.getByRole("listitem")).toHaveCount(2);
    expect(unexpected).toEqual([]);
  });
}
