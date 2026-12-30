import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

const root = new URL("../../../", import.meta.url);
const url = new URL("docs/prototypes/privacy-purposes.html", root).href;
const cases = [
	[
		"本人確認後のログイン",
		"本人確認機能はまだ利用できません。",
		"identity.pairwise-session",
	],
	[
		"マイナンバー（個人番号）",
		"個人番号の入力を求めることはありません。",
		"identity.individual-number-review",
	],
	[
		"歩数や心拍数",
		"端末の健康データは読み取りません。",
		"health.measurements-display",
	],
	[
		"診療に関する書類",
		"書類の選択と送信は利用できません。",
		"clinical.document-review",
	],
	["医療費の集計", "ファイルの出力はできません。", "expenses.export-preview"],
	[
		"アプリの不具合情報",
		"利用状況の送信は無効です。",
		"telemetry.non-pii-diagnostics",
	],
] as const;

test.beforeEach(async ({ page, context }) => {
	await context.setOffline(true);
	await page.goto(url);
});

test("the settings review covers each native purpose once and offers no consent actions", async ({
	page,
}) => {
	const codes = (await page.locator("code").allTextContents()).sort();
	expect(codes).toEqual(
		cases.map(([, , suffix]) => `purpose.${suffix}`).sort(),
	);
	for (const path of [
		"apps/ios/HealthApp/Core/PrivacyBaseline.swift",
		"apps/android/app/src/main/java/com/sunveda/healthapp/platform/PrivacyBaseline.kt",
	]) {
		const source = readFileSync(new URL(path, root), "utf8");
		const ids = Array.from(
			source.matchAll(/\bid\s*[:=]\s*"(purpose\.[^"]+)"/g),
			(m) => m[1],
		);
		expect(ids.sort(), path).toEqual(codes);
	}
	await expect(page.getByRole("complementary")).toContainText(
		"同意の記録機能は未設定です。",
	);
	await expect(
		page.locator(
			"input,textarea,select,a,button,form,iframe,[contenteditable]",
		),
	).toHaveCount(0);
	await expect(page.locator("details[open]")).toHaveCount(0);
});

test("keyboard review keeps the current limit and purpose together at 200 percent", async ({
	page,
}) => {
	await page.setViewportSize({ width: 320, height: 600 });
	await page.evaluate(() => {
		document.documentElement.style.fontSize = "200%";
	});
	const requests: string[] = [];
	page.on("request", (req) => requests.push(req.url()));
	for (const [label, limit, code] of cases) {
		await page.keyboard.press("Tab");
		const control = page.locator("summary").filter({ hasText: label });
		await expect(control).toBeFocused();
		await page.keyboard.press("Enter");
		const item = page.locator("details[open]");
		await expect(item).toHaveCount(1);
		await expect(item.locator("dt")).toHaveText([
			"検討中の利用目的",
			"現在の状態",
			"確認用の項目コード",
		]);
		await expect(item.locator("dd").nth(1)).toContainText(limit);
		await expect(item.locator("code")).toHaveText(`purpose.${code}`);
		await expect(control).toBeFocused();
		expect(
			await page.evaluate(() => document.documentElement.scrollWidth),
		).toBe(320);
	}
	await page.keyboard.press("Space");
	await expect(page.locator("details[open]")).toHaveCount(0);
	expect(requests).toEqual([]);
});

test("leaving or restoring the offline document clears the selected purpose", async ({
	page,
}) => {
	for (const event of ["pagehide", "pageshow", "reload"]) {
		await page.locator("summary").last().press("Enter");
		await expect(page.locator("details[open]")).toHaveCount(1);
		if (event === "reload") await page.reload();
		else
			await page.evaluate(
				(name) =>
					window.dispatchEvent(
						new PageTransitionEvent(name, { persisted: true }),
					),
				event,
			);
		await expect(page.locator("details[open]")).toHaveCount(0);
		await expect(
			page.getByText(/項目を開いても同意にはなりません/),
		).toBeVisible();
	}
});
