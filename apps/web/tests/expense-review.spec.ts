import { expect, test } from "@playwright/test";
import { navigationKey } from "./navigation-key";

test("recalculates an edited case and requires a fresh acknowledgement for each preview", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("link", { name: "医療費サンプルを開く" }).click();
  await expect(
    page.getByRole("link", { name: "医療費", exact: true }),
  ).toHaveAttribute("aria-current", "page");
  const choose = page.getByRole("combobox", {
    name: "サンプルを選択",
    exact: true,
  });
  await expect(choose.locator("option")).toHaveCount(10);
  const requests: string[] = [];
  page.on("request", (request) => {
    if (
      request.method() !== "GET" ||
      new URL(request.url()).origin !== new URL(page.url()).origin
    )
      requests.push(request.url());
  });
  const downloads: string[] = [];
  page.on("download", (download) =>
    downloads.push(download.suggestedFilename()),
  );
  await choose.selectOption("SYNTH-CASE-mixed-documented-and-review");
  const result = page.getByRole("region", { name: "集計結果" });
  await expect(result).toContainText("6,000");
  await expect(result).toContainText("暫定小計");
  await expect(page.getByText(/必要な記録がありません/)).toBeVisible();
  const edit = page.getByRole("checkbox", {
    name: "サンプルの記録あり（SYNTH-LINE-005）",
  });
  const ack = page.getByRole("checkbox", { name: "注意事項を理解しました" });
  const open = page.getByRole("button", { name: "出力プレビューを表示" });
  await expect(ack).toHaveCount(0);
  await edit.check();
  await expect(result).toContainText("15,000");
  await ack.check();
  await edit.uncheck();
  await edit.check();
  await expect(open).toBeDisabled();
  await ack.check();
  await open.click();
  const dialog = page.getByRole("dialog", { name: "出力プレビュー（見本）" });
  await expect(dialog.getByRole("listitem")).toHaveCount(2);
  await expect(dialog).toContainText("15,000");
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(ack).toBeFocused();
  await expect(open).toBeDisabled();
  await choose.selectOption("SYNTH-CASE-empty");
  await expect(
    page.getByText("このサンプルには明細がありません。"),
  ).toBeVisible();
  await expect(open).toHaveCount(0);
  await choose.selectOption("SYNTH-CASE-mixed-documented-and-review");
  await expect(edit).not.toBeChecked();
  expect(requests).toEqual([]);
  expect(downloads).toEqual([]);
});

test("uses a fresh document nonce and keeps mobile content within the viewport", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 740 });
  const failures: string[] = [];
  page.on("pageerror", (error) => failures.push(error.message));
  const policies: string[] = [];
  for (let visit = 0; visit < 2; visit++) {
    const response = await page.goto("/expenses");
    const csp = response?.headers()["content-security-policy"] ?? "";
    const nonce = csp.match(/'nonce-([^']+)'/)?.[1];
    expect(nonce).toBeTruthy();
    expect(
      await page
        .locator("script[nonce]")
        .first()
        .evaluate((node) => (node as HTMLScriptElement).nonce),
    ).toBe(nonce);
    expect(csp).not.toContain("unsafe-inline");
    policies.push(csp);
  }
  expect(policies[0]).not.toEqual(policies[1]);
  await expect(page.locator("html")).toHaveAttribute("lang", "ja");
  await page.getByRole("checkbox", { name: "注意事項を理解しました" }).check();
  await page.getByRole("button", { name: "出力プレビューを表示" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByRole("button", { name: "プレビューを閉じる" }).click();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.getByRole("checkbox", { name: "注意事項を理解しました" }).check();
  await page.getByRole("link", { name: "健康", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "健康", exact: true }),
  ).toBeVisible();
  await page.goBack();
  await expect(
    page.getByRole("checkbox", { name: "注意事項を理解しました" }),
  ).not.toBeChecked();
  expect(failures).toEqual([]);
});

test("a full-document Back resets both the visible controls and the preview gate", async ({
  page,
}) => {
  await page.goto("/expenses");
  const ack = page.getByRole("checkbox", { name: "注意事項を理解しました" });
  await ack.check();
  await page.goto("/settings");
  await page.goBack();
  await expect(ack).not.toBeChecked();
  const open = page.getByRole("button", { name: "出力プレビューを表示" });
  await expect(open).toBeDisabled();
  await ack.check();
  await expect(open).toBeEnabled();
});

test("reload discards an open edited preview and requires a new acknowledgement", async ({
  page,
}) => {
  await page.goto("/expenses");
  const select = page.getByRole("combobox", {
    name: "サンプルを選択",
    exact: true,
  });
  const initial = await select.inputValue();
  const mixed = "SYNTH-CASE-mixed-documented-and-review";
  await select.selectOption(mixed);
  const edit = page.getByRole("checkbox", {
    name: "サンプルの記録あり（SYNTH-LINE-005）",
  });
  await edit.check();
  const acknowledgement = page.getByRole("checkbox", {
    name: "注意事項を理解しました",
  });
  await acknowledgement.check();
  const open = page.getByRole("button", { name: "出力プレビューを表示" });
  await open.click();
  await expect(page.getByRole("dialog")).toContainText("15,000");

  await page.reload();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(select).toHaveValue(initial);
  await expect(acknowledgement).not.toBeChecked();
  await expect(open).toBeDisabled();
  await select.selectOption(mixed);
  await expect(edit).not.toBeChecked();
  await expect(page.getByRole("region", { name: "集計結果" })).toContainText(
    "6,000",
  );
  await expect(acknowledgement).toHaveCount(0);
});

test("reviews applied changes with equal totals and clears them on sample switch", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/expenses");
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
  });
  const choose = page.getByRole("combobox", {
    name: "サンプルを選択",
    exact: true,
  });
  await choose.selectOption("SYNTH-CASE-mixed-documented-and-review");
  const changes = page
    .locator("details")
    .filter({ hasText: "元のサンプルからの変更" });
  await expect(changes).toHaveCount(0);
  const calls: string[] = [];
  page.on("request", (req) => calls.push(req.url()));
  const recording = page
    .getByRole("article")
    .filter({ hasText: "SYNTH-LINE-005" })
    .getByRole("checkbox");
  await recording.check();
  const acknowledgement = page.getByRole("checkbox", {
    name: "注意事項を理解しました",
  });
  await acknowledgement.check();
  await page
    .getByRole("button", { name: "金額を編集（SYNTH-LINE-004）" })
    .click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("支払額（円）").fill("6300");
  await dialog.getByLabel("補填額（円）").fill("300");
  await dialog.getByRole("button", { name: "金額を反映" }).click();
  await expect(page.getByRole("region", { name: "集計結果" })).toContainText(
    "15,000",
  );
  await expect(acknowledgement).not.toBeChecked();
  const toggle = changes.locator("summary");
  await expect(toggle).toContainText("2件");
  await toggle.press("Enter");
  const items = changes.getByRole("listitem");
  await expect(items).toHaveCount(2);
  await expect(items.first()).toContainText("￥6,200 から ￥6,300 へ");
  await expect(items.first()).toContainText("￥200 から ￥300 へ");
  await expect(items.last()).toContainText("なし から あり へ");
  await expect(items.last()).not.toContainText("支払額");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page
    .getByRole("button", { name: "明細を取り除く（SYNTH-LINE-004）" })
    .click();
  await expect(items.first()).toContainText("削除 · SYNTH-LINE-004");
  await expect(
    items
      .first()
      .getByRole("button", { name: "元のサンプルから復元（SYNTH-LINE-004）" }),
  ).toBeEnabled();
  await expect(items.first()).toContainText("￥6,200");
  await expect(items.first()).not.toContainText("￥6,300");
  await page.getByRole("button", { name: /取り消して明細を戻す/ }).click();
  await expect(items.first()).toContainText("￥6,200 から ￥6,300 へ");
  await acknowledgement.check();
  await items
    .first()
    .getByRole("button", { name: "元の明細に戻す（SYNTH-LINE-004）" })
    .press("Enter");
  await expect(
    page.getByRole("combobox", { name: "サンプルの区分（SYNTH-LINE-004）" }),
  ).toBeFocused();
  await expect(acknowledgement).not.toBeChecked();
  await expect(
    page.getByRole("button", { name: "出力プレビューを表示" }),
  ).toBeDisabled();
  await expect(recording).toBeChecked();
  await expect(toggle).toContainText("1件");
  await items
    .first()
    .getByRole("button", { name: "元の明細に戻す（SYNTH-LINE-005）" })
    .press("Enter");
  await expect(changes).toHaveCount(0);
  await expect(recording).not.toBeChecked();
  await expect(acknowledgement).toHaveCount(0);
  await recording.check();
  await expect(toggle).toContainText("1件");
  await choose.selectOption("SYNTH-CASE-empty");
  await expect(changes).toHaveCount(0);
  expect(calls).toEqual([]);
});

test("corrects an over-reimbursed sample, discards uncommitted yen, and resets on reload", async ({
  page,
}) => {
  await page.goto("/expenses");
  const sample = "SYNTH-CASE-over-reimbursed";
  const choose = page.getByRole("combobox", {
    name: "サンプルを選択",
    exact: true,
  });
  await choose.selectOption(sample);
  const result = page.getByRole("region", { name: "集計結果" });
  const edit = page.getByRole("button", {
    name: "金額を編集（SYNTH-LINE-006）",
  });
  const editor = page.getByRole("dialog", { name: "サンプルの金額を編集" });
  const paid = editor.getByLabel("支払額（円）");
  const reimbursed = editor.getByLabel("補填額（円）");
  const submit = editor.getByRole("button", { name: "金額を反映" });
  const ack = page.getByRole("checkbox", { name: "注意事項を理解しました" });
  const open = page.getByRole("button", { name: "出力プレビューを表示" });
  const requests: string[] = [];
  page.on("request", (r) => requests.push(r.url()));
  await edit.click();
  await expect(paid).toHaveValue("10000");
  await expect(reimbursed).toHaveValue("15000");
  await paid.fill("");
  await submit.click();
  await expect(editor.getByRole("alert")).toBeVisible();
  await expect(result).toContainText("暫定小計");
  await paid.fill("１００００");
  await reimbursed.fill("３０００");
  await submit.click();
  await expect(editor).toHaveCount(0);
  await expect(edit).toBeFocused();
  await expect(result).toContainText("7,000");
  await expect(open).toBeDisabled();
  await ack.check();
  await edit.click();
  await paid.fill("90000");
  await page.keyboard.press("Escape");
  await expect(result).toContainText("7,000");
  await expect(ack).not.toBeChecked();
  await ack.check();
  await open.click();
  const preview = page.getByRole("dialog", { name: "出力プレビュー（見本）" });
  await expect(preview.getByRole("listitem")).toContainText("7,000");
  await preview.getByRole("button", { name: "プレビューを閉じる" }).click();
  await edit.click();
  await reimbursed.fill("10000");
  await submit.click();
  await expect(result).toContainText("対象となる金額がありません");
  await expect(ack).toHaveCount(0);
  expect(requests).toEqual([]);
  await page.reload();
  await choose.selectOption(sample);
  await expect(result).toContainText("暫定小計");
  await edit.click();
  await expect(reimbursed).toHaveValue("15000");
});

test("reviews an unclassified line and expires acknowledgement when the category changes", async ({
  page,
}) => {
  await page.goto("/expenses");
  const samples = page.getByRole("combobox", {
    name: "サンプルを選択",
    exact: true,
  });
  await samples.selectOption("SYNTH-CASE-unknown-category");
  const category = page.getByRole("combobox", {
    name: "サンプルの区分（SYNTH-LINE-007）",
  });
  const result = page.getByRole("region", { name: "集計結果" });
  const ack = page.getByRole("checkbox", { name: "注意事項を理解しました" });
  await expect(category).toHaveValue("unspecified_fixture_bucket");
  await expect(page.getByText(/区分を確認してください/)).toBeVisible();
  await category.selectOption({ label: "診察" });
  await expect(result).toContainText("2,500");
  await ack.check();
  await category.selectOption({ label: "歯科治療" });
  await expect(ack).not.toBeChecked();
  await expect(
    page.getByRole("button", { name: "出力プレビューを表示" }),
  ).toBeDisabled();
  await ack.check();
  await page.getByRole("button", { name: "出力プレビューを表示" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("listitem")).toContainText("SYNTH-LINE-007");
  await expect(dialog.getByRole("listitem")).toContainText("2,500");
  await dialog.getByRole("button", { name: "プレビューを閉じる" }).click();
  await category.selectOption({ label: "市販のサプリメント" });
  await expect(page.getByText("対象外の区分", { exact: true })).toBeVisible();
  await expect(result).toContainText("対象となる金額がありません");
  await expect(ack).toHaveCount(0);
  await samples.selectOption("SYNTH-CASE-empty");
  await samples.selectOption("SYNTH-CASE-unknown-category");
  await expect(category).toHaveValue("unspecified_fixture_bucket");
  await expect(page.getByText(/区分を確認してください/)).toBeVisible();
});

test("enters synthetic expense lines from an empty case and previews their contributions", async ({
  page,
}) => {
  await page.goto("/expenses");
  const choose = page.getByRole("combobox", {
    name: "サンプルを選択",
    exact: true,
  });
  await choose.selectOption("SYNTH-CASE-empty");
  const add = page.getByRole("button", {
    name: "サンプル明細を追加",
    exact: true,
  });
  const editor = page.getByRole("dialog", { name: "サンプル明細を追加" });
  const save = editor.getByRole("button", { name: "明細を追加", exact: true });
  const ack = page.getByRole("checkbox", { name: "注意事項を理解しました" });
  const requests: string[] = [];
  page.on("request", (request) => requests.push(request.url()));
  await add.click();
  await save.click();
  await expect(editor.getByRole("alert")).toBeVisible();
  await expect(page.getByRole("article")).toHaveCount(0);
  await editor.getByLabel("支払額（円）").fill("４０００");
  await editor.getByLabel("補填額（円）").fill("５００");
  await editor.getByLabel("サンプルの区分").selectOption("consultation");
  await editor.getByLabel("サンプルの記録あり").check();
  await save.click();
  await expect(add).toBeFocused();
  await expect(page.getByRole("article")).toHaveCount(1);
  await expect(page.getByRole("region", { name: "集計結果" })).toContainText(
    "3,500",
  );
  await ack.check();
  await add.click();
  await page.keyboard.press("Escape");
  await expect(ack).not.toBeChecked();
  await expect(page.getByRole("article")).toHaveCount(1);
  await add.click();
  await editor.getByLabel("支払額（円）").fill("1500");
  await editor.getByLabel("サンプルの区分").selectOption("prescription");
  await save.click();
  await expect(page.getByRole("article").last()).toContainText(
    "必要な記録がありません",
  );
  await expect(ack).toHaveCount(0);
  await page.getByLabel("サンプルの記録あり（SYNTH-LINE-WEB-2）").check();
  await ack.check();
  await page.getByRole("button", { name: "出力プレビューを表示" }).click();
  const preview = page.getByRole("dialog", { name: "出力プレビュー（見本）" });
  await expect(preview).toContainText("5,000");
  await expect(preview.getByRole("listitem")).toHaveCount(2);
  await preview.getByRole("button", { name: "プレビューを閉じる" }).click();
  const changes = page
    .locator("details")
    .filter({ hasText: "元のサンプルからの変更" });
  await changes.locator("summary").press("Enter");
  await expect(changes.getByRole("listitem")).toHaveCount(2);
  await expect(changes.getByRole("listitem").first()).toContainText(
    "追加 · SYNTH-LINE-WEB-1",
  );
  await expect(changes.getByRole("listitem").first()).toContainText("￥4,000");
  const addedLine = "SYNTH-LINE-WEB-2";
  await ack.check();
  await page
    .getByRole("button", { name: `明細を取り除く（${addedLine}）` })
    .click();
  await expect(ack).not.toBeChecked();
  await expect(page.getByRole("region", { name: "集計結果" })).toContainText(
    "3,500",
  );
  await page
    .getByRole("button", { name: `取り消して明細を戻す（${addedLine}）` })
    .click();
  await expect(page.getByRole("region", { name: "集計結果" })).toContainText(
    "5,000",
  );
  await expect(
    page.getByLabel(`サンプルの記録あり（${addedLine}）`),
  ).toBeChecked();
  expect(requests).toEqual([]);
  await page.reload();
  await choose.selectOption("SYNTH-CASE-empty");
  await expect(page.getByRole("article")).toHaveCount(0);
});

test("removes and restores reviewed lines in source order with a fresh acknowledgement", async ({
  page,
}) => {
  await page.goto("/expenses");
  const samples = page.getByRole("combobox", {
    name: "サンプルを選択",
    exact: true,
  });
  await samples.selectOption("SYNTH-CASE-mixed-documented-and-review");
  const result = page.getByRole("region", { name: "集計結果" });
  const remove = (id: string) =>
    page.getByRole("button", { name: `明細を取り除く（${id}）` });
  const undo = page.getByRole("button", { name: /取り消して明細を戻す/ });
  const ack = page.getByRole("checkbox", { name: "注意事項を理解しました" });
  const first = "SYNTH-LINE-004",
    second = "SYNTH-LINE-005";
  await remove(second).click();
  await expect(undo).toBeFocused();
  await expect(result).toContainText("6,000");
  await ack.check();
  await undo.click();
  await expect(remove(second)).toBeFocused();
  await expect(result).toContainText("暫定小計");
  await expect(ack).toHaveCount(0);
  await expect(page.getByRole("article").getByRole("heading")).toHaveText([
    first,
    second,
  ]);
  await remove(first).click();
  await remove(second).click();
  await expect(
    page.getByText("このサンプルには明細がありません。"),
  ).toBeVisible();
  await undo.click();
  await expect(page.getByRole("article")).toHaveCount(1);
  await expect(remove(second)).toBeFocused();
  await samples.selectOption("SYNTH-CASE-empty");
  await samples.selectOption("SYNTH-CASE-mixed-documented-and-review");
  await expect(undo).toHaveCount(0);
  await expect(page.getByRole("article")).toHaveCount(2);
});

test("navigates from a provisional subtotal to each outstanding correction", async ({
  page,
}) => {
  await page.goto("/expenses");
  await page
    .getByLabel("サンプルを選択")
    .selectOption("SYNTH-CASE-mixed-documented-and-review");
  await page.getByRole("button", { name: "サンプル明細を追加" }).click();
  const editor = page.getByRole("dialog");
  await editor.getByLabel("支払額（円）").fill("-100");
  await editor.getByLabel("補填額（円）").fill("200");
  await editor.getByRole("button", { name: "明細を追加", exact: true }).click();

  const list = page.getByRole("list", { name: "要確認の明細" });
  const shortcuts = list.getByRole("button");
  const first = "SYNTH-LINE-005";
  const added = "SYNTH-LINE-WEB-3";
  await expect(shortcuts).toHaveText([
    first + " の記録を確認",
    added + " の金額を確認",
  ]);
  await shortcuts.first().focus();
  await page.keyboard.press("Enter");
  await expect(
    page.getByLabel("サンプルの記録あり（" + first + "）"),
  ).toBeFocused();
  await page.keyboard.press("Space");
  await expect(shortcuts).toHaveCount(1);

  const editAmounts = page.getByRole("button", {
    name: "金額を編集（" + added + "）",
  });
  for (const [shortcut, paid] of [
    ["金額を確認", "100"],
    ["補填額を確認", "300"],
  ]) {
    await list.getByRole("button", { name: added + " の" + shortcut }).click();
    await expect(editAmounts).toBeFocused();
    await page.keyboard.press("Enter");
    await editor.getByLabel("支払額（円）").fill(paid);
    await editor.getByRole("button", { name: "金額を反映" }).click();
  }
  await list.getByRole("button", { name: added + " の区分を確認" }).click();
  const category = page.getByLabel("サンプルの区分（" + added + "）");
  await expect(category).toBeFocused();
  await expect(category).toHaveAccessibleDescription(/区分を確認してください/);
  await category.selectOption("consultation");
  await list.getByRole("button", { name: added + " の記録を確認" }).click();
  await expect(
    page.getByLabel("サンプルの記録あり（" + added + "）"),
  ).toBeFocused();
  await page.keyboard.press("Space");
  await expect(list).toHaveCount(0);
  await expect(page.getByRole("region", { name: "集計結果" })).toContainText(
    "15,100",
  );
  await expect(
    page.getByRole("checkbox", { name: "注意事項を理解しました" }),
  ).not.toBeChecked();
  await expect(
    page.getByRole("button", { name: "出力プレビューを表示" }),
  ).toBeDisabled();
});

test("changing the year clears acknowledgement even when the two totals match", async ({
  page,
}) => {
  await page.goto("/expenses");
  const years = page.getByRole("combobox", { name: "対象年", exact: true });
  const cases = page.getByLabel("サンプルを選択");
  const ack = page.getByRole("checkbox", { name: "注意事項を理解しました" });
  const open = page.getByRole("button", { name: "出力プレビューを表示" });
  const summary = page.getByRole("region", { name: "集計結果" });
  const ids = page.getByRole("article").getByRole("heading");

  await expect(years.locator("option")).toHaveText(["2024年分", "2025年分"]);
  await expect(summary).toContainText("12,000");
  await expect(ids).toHaveText(["SYNTH-LINE-001"]);
  await ack.check();
  await years.selectOption("2025");
  await expect(cases.locator("option")).toHaveText(["処方薬と歯科治療の記録"]);
  await expect(summary).toContainText("2025年分");
  await expect(summary).toContainText("12,000");
  await expect(ids).toHaveText(["SYNTH-LINE-012", "SYNTH-LINE-013"]);
  await expect(ack).not.toBeChecked();
  await expect(open).toBeDisabled();

  await ack.check();
  await open.click();
  const preview = page.getByRole("dialog");
  await expect(preview).toContainText("2025年分");
  await expect(preview.getByRole("listitem")).toHaveText([
    "SYNTH-LINE-012　￥4,000",
    "SYNTH-LINE-013　￥8,000",
  ]);
  await preview.getByRole("button", { name: "プレビューを閉じる" }).click();

  await page
    .getByRole("button", { name: "明細を取り除く（SYNTH-LINE-012）" })
    .click();
  await expect(summary).toContainText("8,000");
  await ack.check();
  await years.selectOption("2024");
  await expect(ids).toHaveText(["SYNTH-LINE-001"]);
  await expect(ack).not.toBeChecked();
  await expect(
    page.getByRole("button", { name: /取り消して明細を戻す/ }),
  ).toHaveCount(0);
  await years.selectOption("2025");
  await expect(ids).toHaveText(["SYNTH-LINE-012", "SYNTH-LINE-013"]);
  await expect(summary).toContainText("12,000");
  await expect(open).toBeDisabled();
});

test("a large-text preview opens at its heading and keeps the reviewed lines after rotation", async ({
  page,
}) => {
  const tab = await navigationKey(page);
  await page.setViewportSize({ width: 320, height: 480 });
  await page.goto("/expenses");
  await page
    .getByRole("combobox", { name: "対象年", exact: true })
    .selectOption("2025");
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
  });
  const ack = page.getByRole("checkbox", { name: "注意事項を理解しました" });
  const open = page.getByRole("button", { name: "出力プレビューを表示" });
  const dialog = page.getByRole("dialog", { name: "出力プレビュー（見本）" });
  const title = dialog.getByRole("heading");
  const close = dialog.getByRole("button", { name: "プレビューを閉じる" });
  for (const viewport of [
    { width: 480, height: 320 },
    { width: 320, height: 480 },
  ]) {
    await ack.check();
    await open.click();
    await expect(title).toBeInViewport();
    await expect(title).toBeFocused();
    await page.setViewportSize(viewport);
    await expect(dialog.getByRole("listitem")).toHaveText([
      "SYNTH-LINE-012　￥4,000",
      "SYNTH-LINE-013　￥8,000",
    ]);
    expect(
      await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth),
    ).toBe(true);
    await page.keyboard.press(tab);
    await expect(close).toBeFocused();
    await expect(close).toBeInViewport();
    await page.keyboard.press("Enter");
    await expect(dialog).toHaveCount(0);
    await expect(ack).toBeFocused();
    await expect(ack).not.toBeChecked();
    await expect(open).toBeDisabled();
  }
});

for (const adding of [false, true]) {
  test(`large text directs invalid yen to the first affected field when ${adding ? "adding" : "editing"}`, async ({
    page,
  }) => {
    await page.setViewportSize({ width: 320, height: 480 });
    await page.goto("/expenses");
    await page
      .getByRole("combobox", { name: "サンプルを選択", exact: true })
      .selectOption(adding ? "SYNTH-CASE-empty" : "SYNTH-CASE-over-reimbursed");
    await page.evaluate(() => {
      document.documentElement.style.fontSize = "200%";
    });
    const trigger = page.getByRole("button", {
      name: adding ? "サンプル明細を追加" : "金額を編集（SYNTH-LINE-006）",
      exact: true,
    });
    const dialog = page.getByRole("dialog");
    const paid = dialog.getByLabel("支払額（円）");
    const reimbursed = dialog.getByLabel("補填額（円）");
    const save = dialog.getByRole("button", {
      name: adding ? "明細を追加" : "金額を反映",
      exact: true,
    });
    const requests: string[] = [];
    page.on("request", (r) => requests.push(r.url()));
    await trigger.click();
    await paid.fill("10,000");
    await reimbursed.fill("1.5");
    await save.click();
    await expect(paid).toBeFocused();
    await expect(paid).toBeInViewport();
    const hints = dialog.getByText("整数・範囲を確認", { exact: true });
    await expect(hints).toHaveCount(2);
    await expect(hints.first()).toBeInViewport({ ratio: 1 });
    expect(
      await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth),
    ).toBe(true);
    for (const field of [paid, reimbursed]) {
      await expect(field).toHaveAttribute("aria-invalid", "true");
      await expect(field).toHaveAccessibleDescription(/整数/);
    }
    await paid.fill("１００００");
    await expect(paid).not.toHaveAttribute("aria-invalid", "true");
    await expect(paid).toHaveAccessibleDescription("");
    await expect(reimbursed).toHaveValue("1.5");
    await page.setViewportSize({ width: 480, height: 320 });
    for (let i = 0; i < 2; i++) {
      await save.click();
      await expect(reimbursed).toBeFocused();
      await expect(reimbursed).toBeInViewport();
      await expect(hints).toHaveCount(1);
      await expect(hints).toBeInViewport({ ratio: 1 });
      expect(
        await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth),
      ).toBe(true);
      await expect(paid).toHaveValue("１００００");
    }
    await reimbursed.fill("３０００");
    await expect(dialog.getByRole("alert")).toHaveCount(0);
    await expect(reimbursed).toHaveAccessibleDescription("");
    await page.keyboard.press("Escape");
    await expect(trigger).toBeFocused();
    await trigger.click();
    await expect(paid).toHaveValue(adding ? "" : "10000");
    await expect(reimbursed).toHaveValue(adding ? "0" : "15000");
    await expect(dialog.getByRole("alert")).toHaveCount(0);
    await page.keyboard.press("Escape");
    expect(requests).toEqual([]);
  });
}

test("recovers the original lines after two removals without replaying deleted edits", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/expenses");
  await page
    .getByRole("combobox", { name: "サンプルを選択", exact: true })
    .selectOption("SYNTH-CASE-mixed-documented-and-review");
  const calls: string[] = [];
  page.on("request", (req) => calls.push(req.url()));
  const recording = page
    .getByRole("article")
    .filter({ hasText: "SYNTH-LINE-005" })
    .getByRole("checkbox");
  await recording.check();
  const changes = page.locator(".sample-changes");
  await changes.locator("summary").press("Enter");
  const button = (text: string, n: number) =>
    page.getByRole("button", {
      name: `${text}（SYNTH-LINE-00${n}）`,
      exact: true,
    });
  for (const n of [5, 4]) await button("明細を取り除く", n).press("Enter");
  await expect(page.getByRole("article")).toHaveCount(0);
  await button("元のサンプルから復元", 4).press("Enter");
  await expect(
    page.getByRole("button", { name: /取り消して明細を戻す/ }),
  ).toHaveCount(0);
  const ack = page.getByRole("checkbox", { name: "注意事項を理解しました" });
  await ack.check();
  await button("元のサンプルから復元", 5).press("Enter");
  await expect(
    page.getByRole("combobox", { name: "サンプルの区分（SYNTH-LINE-005）" }),
  ).toBeFocused();
  await expect(page.getByRole("article").locator("h3")).toHaveText([
    "SYNTH-LINE-004",
    "SYNTH-LINE-005",
  ]);
  await expect(changes).toHaveCount(0);
  await expect(recording).not.toBeChecked();
  await expect(ack).toHaveCount(0);
  expect(calls).toEqual([]);
});

test("cancel keeps edits and reset restores the chosen sample without changing year", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/expenses");
  const choose = page.getByRole("combobox", {
    name: "サンプルを選択",
    exact: true,
  });
  const id = "SYNTH-CASE-mixed-documented-and-review";
  await choose.selectOption(id);
  const year = page.getByRole("combobox", { name: "対象年", exact: true });
  const selected = await year.inputValue();
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
  });
  const calls: string[] = [];
  page.on("request", (req) => calls.push(req.url()));
  const changes = page.locator(".sample-changes");
  const reset = changes.getByRole("button", {
    name: "すべての変更を取り消す",
    exact: true,
  });
  const dialog = page.getByRole("dialog", {
    name: "元のサンプルに戻しますか？",
  });
  const keep = dialog.getByRole("button", { name: "編集を続ける" });
  const ack = page.getByRole("checkbox", { name: "注意事項を理解しました" });
  await page
    .getByRole("button", { name: "明細を取り除く（SYNTH-LINE-005）" })
    .click();
  await ack.check();
  await changes.locator("summary").press("Enter");
  for (const cancel of ["escape", "keep"]) {
    await reset.press("Enter");
    await expect(keep).toBeFocused();
    await expect(dialog.getByRole("heading")).toBeInViewport({ ratio: 1 });
    await expect(keep).toBeInViewport({ ratio: 1 });
    expect(
      await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth),
    ).toBe(true);
    if (cancel === "escape") await page.keyboard.press("Escape");
    else await keep.press("Enter");
    await expect(reset).toBeFocused();
    await expect(ack).toBeChecked();
    await expect(
      page.getByRole("button", { name: /取り消して明細を戻す/ }),
    ).toBeVisible();
  }
  await reset.press("Enter");
  await dialog
    .getByRole("button", { name: "元のサンプルに戻す", exact: true })
    .press("Enter");
  await expect(page.getByRole("region", { name: "集計結果" })).toBeFocused();
  await expect(page.getByRole("article")).toHaveCount(2);
  await expect(
    page.getByRole("button", { name: /取り消して明細を戻す/ }),
  ).toHaveCount(0);
  await expect(changes).toHaveCount(0);
  await expect(ack).toHaveCount(0);
  await expect(year).toHaveValue(selected);
  await expect(choose).toHaveValue(id);
  expect(calls).toEqual([]);
});

test("compares provisional and ready totals with each changed contribution", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/expenses");
  const requests: string[] = [];
  page.on("request", (req) => requests.push(req.method()));
  await page
    .getByLabel("サンプルを選択")
    .selectOption("SYNTH-CASE-mixed-documented-and-review");
  const changes = page.locator(".sample-changes");
  const totals = changes.locator(".sample-totals");
  const first = page.getByLabel("サンプルの区分（SYNTH-LINE-004）");
  const second = page.getByLabel("サンプルの記録あり（SYNTH-LINE-005）");
  await second.check();
  await changes.locator("summary").press("Enter");
  await expect(totals.locator("dd")).toHaveText([
    "暫定小計 ￥6,000",
    "集計額 ￥15,000",
    "￥9,000 増加",
  ]);
  await expect(changes.getByRole("listitem")).toContainText(
    "要確認（必要な記録がありません） ￥0 から 集計対象 ￥9,000 へ",
  );
  await first.selectOption("cosmetic");
  await expect(totals.locator("dd").last()).toHaveText("￥3,000 増加");
  await expect(changes.getByRole("listitem").first()).toContainText(
    "集計対象 ￥6,000 から 対象外の区分 ￥0 へ",
  );
  await second.uncheck();
  await expect(totals.locator("dd")).toHaveText([
    "暫定小計 ￥6,000",
    "暫定小計 ￥0",
    "￥6,000 減少",
  ]);
  await first.selectOption("inpatient");
  await expect(totals.locator("dd").last()).toHaveText("変化なし");
  await expect(changes.getByRole("listitem")).toContainText(
    "集計対象 ￥6,000（変化なし）",
  );
  await page
    .getByRole("button", { name: "明細を取り除く（SYNTH-LINE-005）" })
    .click();
  await expect(totals.locator("dd")).toHaveText([
    "暫定小計 ￥6,000",
    "集計額 ￥6,000",
    "変化なし",
  ]);
  await expect(changes.getByRole("listitem").last()).toContainText(
    "要確認（必要な記録がありません） ￥0 から 明細なし へ",
  );
  await page
    .getByRole("button", { name: "明細を取り除く（SYNTH-LINE-004）" })
    .click();
  await expect(totals.locator("dd").nth(1)).toHaveText(
    "対象となる金額がありません ￥0",
  );
  expect(requests).toEqual([]);
});
