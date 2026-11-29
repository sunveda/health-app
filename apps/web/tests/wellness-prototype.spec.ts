import { expect, type Page, test } from "@playwright/test";

const prototype = new URL(
	"../../../docs/prototypes/wellness-purpose.html",
	import.meta.url,
).href;
const result = (page: Page) => page.getByRole("region");

async function read(page: Page, metric: "歩数" | "心拍数") {
	await page.getByRole("button", { name: `${metric}の利用目的` }).click();
	await page.getByRole("button", { name: `架空の${metric}を表示` }).click();
	await expect(result(page)).toBeFocused();
}

test.beforeEach(async ({ context, page }) => {
	await context.setOffline(true);
	await page.goto(prototype);
});

test("dismissal restores focus and preserves the last result", async ({
	page,
}) => {
	const steps = page.getByRole("button", { name: "歩数の利用目的" });
	await steps.click();
	await page.keyboard.press("Escape");
	await expect(steps).toBeFocused();
	await expect(result(page)).toHaveCount(0);
	await read(page, "歩数");
	const before = await result(page).textContent();
	const heart = page.getByRole("button", { name: "心拍数の利用目的" });
	await heart.click();
	await page.getByRole("button", { name: "閉じる" }).click();
	await expect(heart).toBeFocused();
	expect(await result(page).textContent()).toBe(before);
});

test("both iOS empty scenarios produce the same per-metric result", async ({
	page,
}) => {
	for (const metric of ["歩数", "心拍数"] as const) {
		await page.getByLabel("確認用のシナリオ").selectOption("ios-empty");
		await read(page, metric);
		const empty = await result(page).textContent();
		await expect(result(page)).toContainText(
			"この期間に表示できるデータはありません",
		);
		await expect(result(page).getByRole("listitem")).toHaveCount(0);
		await page.getByLabel("確認用のシナリオ").selectOption("ios-withheld");
		await expect(result(page)).toHaveCount(0);
		await read(page, metric);
		expect(await result(page).textContent()).toBe(empty);
	}
});

test("limited history preserves a measured zero and omits missing dates", async ({
	page,
}) => {
	await page.getByLabel("確認用のシナリオ").selectOption("ios-limited");
	await read(page, "歩数");
	await expect(result(page).getByRole("listitem")).toHaveText([
		"11月2日：0歩",
		"11月3日：600歩",
	]);
	await read(page, "心拍数");
	await expect(result(page).getByRole("listitem")).toHaveText([
		"11月3日：72回/分",
	]);
});

test("Android rechecks each metric and drops stale records on access loss", async ({
	page,
}) => {
	const scenario = page.getByLabel("確認用のシナリオ");
	await scenario.selectOption("android-both");
	await read(page, "歩数");
	await result(page)
		.getByRole("button", { name: "読み取り中の権限取り消しを試す" })
		.click();
	await expect(result(page)).toBeFocused();
	await expect(result(page)).toContainText("読み取り中に権限が変更されました");
	await expect(page.getByText("11月3日：600歩")).toHaveCount(0);
	await read(page, "歩数");
	await expect(result(page)).toContainText("歩数を読み取るには");
	await read(page, "心拍数");
	await expect(result(page).getByRole("listitem")).toHaveText([
		"11月3日：72回/分",
	]);
	await scenario.selectOption("android-steps");
	await read(page, "心拍数");
	await expect(result(page)).toContainText("心拍数を読み取るには");
	await expect(result(page).getByRole("listitem")).toHaveCount(0);
	await read(page, "歩数");
	await expect(result(page).getByRole("listitem")).toHaveCount(2);
	await page.reload();
	await expect(result(page)).toHaveCount(0);
	await expect(scenario).toHaveValue("ios-empty");
});
