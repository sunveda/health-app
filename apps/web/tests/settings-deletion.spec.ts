import { expect, test } from "@playwright/test";

test("Settings opens a reviewed sample and distinguishes interrupted deletion from completion", async ({
  page,
  context,
  baseURL,
}) => {
  const origin = baseURL && new URL(baseURL).origin;
  const unexpected: string[] = [];
  page.on("filechooser", () => unexpected.push("file chooser"));
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (
      url.origin !== origin ||
      request.method() !== "GET" ||
      url.pathname.startsWith("/api/")
    ) {
      unexpected.push(request.method() + " " + url.pathname);
    }
  });
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/settings");
  const entry = page.getByRole("region", { name: "データの削除" });
  await expect(entry).toContainText("削除を依頼することはできません");
  const link = entry.getByRole("link", { name: "架空の文書で削除を試す" });
  await link.focus();
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("link", { name: "設定", exact: true }),
  ).toHaveAttribute("aria-current", "location");
  const status = page.getByRole("status");
  await expect(status).toHaveText("この版は確認済みです。");
  const viewer = page.getByLabel("サンプルの利用者");
  await viewer.selectOption("other");
  await expect(page.getByRole("button")).toHaveCount(0);
  await viewer.selectOption("owner");
  const open = page.getByRole("button", { name: "サンプル文書を開く" });
  await open.click();
  await expect(page.getByText("第1版")).toBeVisible();
  await page.getByRole("button", { name: "サンプルを削除する" }).click();
  await expect(status).toContainText("削除処理中");
  await expect(page.getByText("第1版")).toHaveCount(0);
  await page.getByRole("button", { name: "削除の中断を試す" }).click();
  await expect(status).toContainText("削除は完了していません");
  await expect(open).toHaveCount(0);
  await page.getByRole("button", { name: "削除を再試行する" }).click();
  await expect(status).toContainText("サンプルの削除が完了しました");
  await page.getByRole("link", { name: "新しいサンプルでやり直す" }).click();
  await expect(page).toHaveURL(/\/settings\/data-deletion$/);
  await expect(status).toHaveText("この版は確認済みです。");
  await page.getByRole("link", { name: "設定のデータ削除に戻る" }).click();
  await expect(
    page.getByRole("heading", { name: "データの削除", exact: true }),
  ).toBeFocused();
  expect(unexpected).toEqual([]);
  expect(await context.cookies()).toEqual([]);
});
