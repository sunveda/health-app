import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

function nativePurposes(path: string) {
  const source = readFileSync(new URL(path, import.meta.url), "utf8");
  return [...source.matchAll(/\bid\s*[:=]\s*"(purpose\.[a-z.-]+)"/g)]
    .map((match) => match[1])
    .sort();
}

test("Settings lists the same data purposes as both native registries", async ({
  page,
}) => {
  const ios = nativePurposes("../../ios/HealthApp/Core/PrivacyBaseline.swift");
  const android = nativePurposes(
    "../../android/app/src/main/java/com/sunveda/healthapp/platform/PrivacyBaseline.kt",
  );
  expect(ios).toHaveLength(6);
  expect(android).toEqual(ios);
  await page.goto("/settings");
  const registry = page
    .locator("section")
    .filter({ has: page.getByRole("heading", { name: "データの利用目的" }) });
  const ids = await registry.locator("code").allTextContents();
  expect(ids.sort()).toEqual(ios);
  await expect(registry.getByRole("heading", { level: 3 })).toHaveCount(
    ios.length,
  );
  await expect(
    page.getByText("同意の記録", { exact: true }).locator("+ dd"),
  ).toHaveText("未設定");
  await expect(registry.locator("input, button, form")).toHaveCount(0);
});

test("Health and Expenses link to the matching purpose without requesting access", async ({
  page,
  baseURL,
}) => {
  const origin = baseURL && new URL(baseURL).origin;
  const unexpected: string[] = [];
  page.on("filechooser", () => unexpected.push("filechooser"));
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (
      request.method() !== "GET" ||
      url.origin !== origin ||
      url.pathname.startsWith("/api/")
    )
      unexpected.push(`${request.method()} ${url.pathname}`);
  });
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/health");
  for (const [label, value] of [
    ["端末の健康データ", "この端末では利用できません"],
    ["読み取り許可", "未確認"],
    ["読み取りが許可された項目", "なし"],
    ["同期機能", "無効"],
    ["同期の状態", "未設定"],
    ["文書の取り込み", "未設定"],
  ]) {
    await expect(
      page.getByText(label, { exact: true }).locator("+ dd"),
    ).toHaveText(value);
  }
  for (const [route, label, purpose, title] of [
    [
      "/health",
      "健康測定値の利用目的を確認",
      "purpose.health.measurements-display",
      "健康測定値の表示",
    ],
    [
      "/health",
      "臨床文書の利用目的を確認",
      "purpose.clinical.document-review",
      "臨床文書の確認",
    ],
    [
      "/expenses",
      "医療費の利用目的を確認",
      "purpose.expenses.export-preview",
      "医療費の集計と出力前の確認",
    ],
  ]) {
    await page.goto(route);
    const link = page.getByRole("link", { name: label });
    await link.focus();
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(`/settings#${purpose}`);
    await expect(
      page.getByRole("heading", { name: title, exact: true }),
    ).toBeFocused();
    await expect(
      page.getByRole("link", { name: "設定", exact: true }),
    ).toHaveAttribute("aria-current", "page");
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
  }
  expect(unexpected).toEqual([]);
});

test("Home explains blocked identity and leads keyboard users to both purposes", async ({
  page,
  context,
  browserName,
  baseURL,
}) => {
  const origin = baseURL && new URL(baseURL).origin;
  const externalOrAuth: string[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (
      request.method() !== "GET" ||
      url.origin !== origin ||
      url.pathname.startsWith("/api/")
    )
      externalOrAuth.push(request.url());
  });
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/");
  const toggle = page
    .locator("summary")
    .filter({ hasText: "本人確認が利用できない理由" });
  const explanation = page.getByRole("link", { name: "設定で詳しく確認する" });
  await expect(explanation).toBeHidden();
  await toggle.focus();
  await page.keyboard.press("Enter");
  await expect(explanation).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(explanation).toBeHidden();
  await expect(toggle).toBeFocused();
  await page.keyboard.press("Enter");
  // macOS WebKit uses Option+Tab to include links with its default keyboard settings.
  await page.keyboard.press(
    browserName === "webkit" && process.platform === "darwin"
      ? "Alt+Tab"
      : "Tab",
  );
  await expect(explanation).toBeFocused();
  await page.keyboard.press("Enter");
  const reason = page.getByRole("heading", {
    name: "本人確認がまだ利用できない理由",
  });
  await expect(reason).toBeFocused();
  await page.reload();
  await expect(reason).toBeVisible();
  const identity = page.locator("section").filter({ has: reason });
  await expect(
    identity.getByText("ログイン", { exact: true }).locator("+ dd"),
  ).toHaveText("未設定");
  await expect(identity.locator("input,form,button")).toHaveCount(0);
  for (const [name, title] of [
    ["本人確認とログインの利用目的を確認", "本人確認とログイン"],
    ["マイナンバーの取り扱いを確認", "マイナンバーの取り扱い"],
  ]) {
    await identity.getByRole("link", { name }).click();
    await expect(
      page.getByRole("heading", { name: title, exact: true }),
    ).toBeFocused();
  }
  await identity.getByRole("link", { name: "架空の医療費明細" }).click();
  await expect(page).toHaveURL("/expenses");
  await expect(page.getByRole("region", { name: "集計結果" })).toBeVisible();
  expect(await context.cookies()).toEqual([]);
  expect(externalOrAuth).toEqual([]);
});

test("Settings explains the guest session and account-only sign-in methods", async ({
  page,
  context,
}) => {
  await page.goto("/settings");
  const session = page.getByRole("region", {
    name: "アカウントのログイン状況",
  });
  await expect(
    session.getByText("このブラウザのログイン方法").locator("+ dd"),
  ).toHaveText("ログインしていません");
  await expect(
    session.getByText("ログイン中の端末").locator("+ dd"),
  ).toHaveText("アカウントに接続していないため確認できません");
  await expect(
    session.getByText("このブラウザではログアウトの操作は不要です。"),
  ).toBeVisible();
  await expect(session.locator("input, button, form")).toHaveCount(0);
  const explanation = session.getByText(/パスキーやメールのワンタイムコード/);
  await expect(explanation).toBeHidden();
  await session.locator("summary").focus();
  await page.keyboard.press("Enter");
  await expect(explanation).toBeVisible();
  await expect(explanation).toContainText(
    "マイナンバーカードによる本人確認は別の手続きです",
  );
  const reason = session.getByRole("link", {
    name: "本人確認の準備状況を確認する",
  });
  await reason.focus();
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("heading", { name: "本人確認がまだ利用できない理由" }),
  ).toBeFocused();
  expect(await context.cookies()).toEqual([]);
});

test("returning from the expense purpose starts a fresh review", async ({
  page,
}) => {
  await page.goto("/expenses");
  await page.getByRole("button", { name: "金額を編集" }).first().click();
  await page.getByLabel("支払額（円）").fill("16000");
  await page.getByRole("button", { name: "金額を反映" }).click();
  const summary = page.getByRole("region", { name: "集計結果" });
  await expect(summary).toContainText("13,000");
  await page.getByRole("checkbox", { name: "注意事項を理解しました" }).check();
  await page.getByRole("link", { name: "医療費の利用目的を確認" }).click();
  await expect(
    page.getByRole("heading", { name: "医療費の集計と出力前の確認" }),
  ).toBeFocused();
  await page.goBack();
  await expect(summary).toContainText("12,000");
  await expect(
    page.getByRole("checkbox", { name: "注意事項を理解しました" }),
  ).not.toBeChecked();
  await expect(
    page.getByRole("button", { name: "出力プレビューを表示" }),
  ).toBeDisabled();
});
