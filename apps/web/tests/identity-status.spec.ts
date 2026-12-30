import { expect, type Page, test } from "@playwright/test";

const url = new URL(
	"../../../docs/prototypes/identity-status.html",
	import.meta.url,
).href;
const example = (page: Page) => page.getByRole("region");
const choose = (page: Page, label: string) =>
	page.getByRole("button", { name: label, exact: true }).press("Enter");
const unavailable = "本人確認機能はまだ利用できません";
async function restricted(page: Page) {
	await expect(
		example(page).getByText("未確認", { exact: true }),
	).toBeVisible();
	await expect(example(page)).toContainText(
		"本人確認が必要な機能は利用できません。",
	);
	await expect(page.locator("input,textarea,a,form,iframe")).toHaveCount(0);
}
test.beforeEach(async ({ page, context }) => {
	await context.setOffline(true);
	await page.goto(url);
});

test("settings copy starts unavailable and every interrupted example stays signed out", async ({
	page,
}) => {
	await expect(example(page)).toHaveAccessibleName(unavailable);
	await restricted(page);
	for (const [label, message] of [
		["途中でキャンセル", "本人確認をキャンセルしました"],
		["有効期限切れ", "操作の有効期限が切れました"],
		["別の操作への応答", "今回の操作を確認できません"],
	]) {
		await choose(page, label);
		await expect(example(page)).toBeFocused();
		await expect(example(page)).toHaveAccessibleName(message);
		await expect(example(page)).toContainText("ログインしていません");
		await expect(example(page).getByRole("button")).toHaveCount(1);
		await restricted(page);
	}
	await choose(page, "最初の表示に戻る");
	await expect(page.getByRole("button", { name: "現在の設定" })).toBeFocused();
	await expect(example(page)).toHaveAccessibleName(unavailable);
});
for (const [label, method] of [
	["パスキーを使った場合", "パスキー"],
	["メールで復旧した場合", "メールのワンタイムパスワード"],
]) {
	test(`settings copy for ${method} never grants identity access or retains the previous method`, async ({
		page,
	}) => {
		await page.setViewportSize({ width: 320, height: 560 });
		await page.evaluate(() => {
			document.documentElement.style.fontSize = "200%";
		});
		await choose(page, label);
		for (const stage of ["initial", "refresh"]) {
			if (stage === "refresh") await choose(page, "再表示した場合");
			await expect(example(page)).toHaveAccessibleName(
				"アプリのアカウントのみ",
			);
			await expect(example(page)).toBeFocused();
			await expect(page.locator("#account")).toContainText(method);
			await restricted(page);
			expect(
				await page.evaluate(() => document.documentElement.scrollWidth),
			).toBe(320);
		}
		await choose(page, "サインアウト後の表示");
		await expect(example(page)).toBeFocused();
		await expect(example(page)).not.toContainText(method);
		await expect(example(page)).toContainText("ログインしていません");
		await restricted(page);
	});
}
test("settings copy forgets the previous example on pagehide, cache restoration and reload", async ({
	page,
}) => {
	const requests: string[] = [];
	page.on("request", (request) => requests.push(request.url()));
	for (const event of ["pagehide", "pageshow", "reload"]) {
		await choose(page, "パスキーを使った場合");
		const stale = await page.locator("#actions button").first().elementHandle();
		if (event === "reload") await page.reload();
		else {
			await page.evaluate(
				(name) =>
					window.dispatchEvent(
						new PageTransitionEvent(name, { persisted: true }),
					),
				event,
			);
			await stale.evaluate((button) => (button as HTMLButtonElement).click());
		}
		await expect(example(page)).toHaveAccessibleName(unavailable);
		await expect(example(page)).not.toContainText("パスキー");
		await restricted(page);
	}
	expect(requests.filter((request) => request !== url)).toEqual([]);
});
