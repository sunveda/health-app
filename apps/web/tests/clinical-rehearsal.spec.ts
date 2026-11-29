import { test, expect } from "@playwright/test";

test("a reviewer can inspect a clean sample and retry interrupted deletion on a phone", async ({
  page,
  browserName,
}) => {
  // macOS WebKit uses Option-Tab to include buttons and links.
  const nextControl =
    browserName === "webkit" && process.platform === "darwin"
      ? "Alt+Tab"
      : "Tab";
  const unexpected: string[] = [];
  page.on("filechooser", () => unexpected.push("file chooser"));
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (
      request.method() !== "GET" ||
      url.origin !== "http://127.0.0.1:3917" ||
      url.pathname.startsWith("/api/")
    )
      unexpected.push(request.method() + " " + url.pathname);
  });
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/health");
  const entry = page.getByRole("link", {
    name: "架空の文書で確認と削除を試す",
  });
  await entry.focus();
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("link", { name: "健康", exact: true }),
  ).toHaveAttribute("aria-current", "location");
  const status = page.getByRole("status");
  const viewer = page.getByLabel("サンプルの利用者");
  await page.getByRole("button", { name: "架空の文書を隔離する" }).click();
  await expect(status).toContainText("隔離中");
  const nextActions = page.getByRole("group", { name: "次の操作" });
  await expect(nextActions).toBeFocused();
  await page.keyboard.press(nextControl);
  await expect(
    page.getByRole("button", { name: "検査成功を試す" }),
  ).toBeFocused();
  await expect(
    page.getByRole("button", { name: "サンプル文書を開く" }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "検査成功を試す" }).click();
  await page.getByRole("button", { name: "サンプル文書を開く" }).click();
  await expect(page.getByText("第1版")).toBeVisible();
  await viewer.selectOption("other");
  await expect(page.getByText("第1版")).toHaveCount(0);
  await expect(status).toHaveText("この利用者が確認できる文書はありません。");
  await expect(page.getByRole("button")).toHaveCount(0);
  await viewer.selectOption("signedOut");
  await expect(status).toHaveText("ログアウト中です。");
  await viewer.selectOption("owner");
  await expect(
    page.getByRole("button", { name: "この版を確認済みにする" }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "サンプル文書を開く" }).click();
  await page.getByRole("button", { name: "この版を確認済みにする" }).click();
  await expect(status).toContainText("確認済み");
  await page.getByRole("button", { name: "サンプル文書を開く" }).click();
  await expect(status).toContainText("確認済みの版を閲覧中");
  await expect(page.getByText("第1版")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "この版を確認済みにする" }),
  ).toHaveCount(0);
  await viewer.selectOption("other");
  await expect(page.getByText("第1版")).toHaveCount(0);
  await viewer.selectOption("owner");
  await expect(status).toContainText("確認済み");
  await page.getByRole("button", { name: "サンプル文書を開く" }).click();
  await page.getByRole("button", { name: "サンプルを削除する" }).click();
  await page.getByRole("button", { name: "削除の中断を試す" }).click();
  await expect(status).toContainText("削除は完了していません");
  await page.getByRole("button", { name: "削除を再試行する" }).click();
  await expect(status).toContainText("削除が完了");
  await expect(page.locator('input[type="file"]')).toHaveCount(0);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await expect(nextActions).toBeFocused();
  await page.keyboard.press(nextControl);
  await expect(
    page.getByRole("link", { name: "新しいサンプルでやり直す" }),
  ).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(status).toContainText("未開始");
  expect(unexpected).toEqual([]);
});

test("failed scans and deletion while quarantined offer cleanup without opening a review", async ({
  page,
}) => {
  for (const action of [
    "検査による拒否を試す",
    "検査エラーを試す",
    "サンプルを削除する",
  ]) {
    await page.goto("/health/clinical-sample");
    await page.getByRole("button", { name: "架空の文書を隔離する" }).click();
    await page.getByRole("button", { name: action }).click();
    await expect(page.getByRole("status")).toContainText(
      action === "サンプルを削除する" ? "削除処理中" : "受け付けられません",
    );
    await expect(
      page.getByRole("button", { name: "サンプル文書を開く" }),
    ).toHaveCount(0);
    await page.getByRole("button", { name: "削除処理を完了する" }).click();
    await expect(page.getByRole("status")).toContainText("削除が完了");
  }
  await page.getByRole("link", { name: "健康に戻る" }).click();
  await expect(
    page.getByText("文書の取り込み", { exact: true }).locator("+ dd"),
  ).toHaveText("未設定");
});

test("retention expiry hides the revision and a late scan cannot reopen it", async ({
  page,
}) => {
  for (const reviewOpen of [false, true]) {
    await page.goto("/health/clinical-sample");
    const button = (name: string) =>
      page.getByRole("button", { name, exact: true });
    const status = page.getByRole("status");
    await button("架空の文書を隔離する").click();
    if (reviewOpen) {
      await button("検査成功を試す").click();
      await button("サンプル文書を開く").click();
      await expect(page.getByText("第1版")).toBeVisible();
    }
    await button("保管期限の経過を試す").click();
    await expect(status).toContainText("保管期限が過ぎた");
    await expect(page.getByText("第1版")).toHaveCount(0);
    await button("遅れて届いた検査成功の結果を試す").click();
    await expect(status).toContainText("検査結果は反映されません");
    await expect(button("サンプル文書を開く")).toHaveCount(0);
    await button("削除の中断を試す").click();
    await expect(status).toContainText("削除は完了していません");
    await button("削除を再試行する").click();
    await expect(status).toContainText("削除が完了");
  }
});
