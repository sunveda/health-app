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

test("the focused result describes the selected date and current outcome", async ({
	page,
}) => {
	const scenario = page.getByLabel("確認用のシナリオ");
	const date = page.getByLabel("対象期間（2026年11月）");
	const region = result(page);
	await scenario.selectOption("ios-limited");
	await date.selectOption("2");
	await read(page, "歩数");
	const period = "対象期間：2026年11月2日 ";
	await expect(region).toHaveAccessibleDescription(period + "11月2日：0歩");
	await region
		.getByRole("button", { name: "空の読み取り結果で更新する（見本）" })
		.press("Enter");
	await expect(region).toBeFocused();
	await expect(region).toHaveAccessibleDescription(
		period + "この期間に表示できるデータはありません",
	);
	await region
		.getByRole("button", { name: "もう一度読み取る（見本）" })
		.press("Enter");
	await expect(region).toHaveAccessibleDescription(
		period + "11月2日：0歩 （再読み取り済み）",
	);

	await scenario.selectOption("android-none");
	await read(page, "心拍数");
	await expect(region).toHaveAccessibleDescription(
		period + "心拍数を読み取るには、この項目の読み取り権限が必要です。",
	);
	await region
		.getByRole("button", { name: "心拍数の読み取り許可を試す" })
		.press("Enter");
	await page.getByRole("button", { name: "心拍数だけ許可する" }).press("Enter");
	await expect(region).toBeFocused();
	await expect(region).toHaveAccessibleDescription(
		period + "見本で心拍数の読み取りを許可しました。",
	);
	await region
		.getByRole("button", { name: "架空の心拍数を表示" })
		.press("Enter");
	await region
		.getByRole("button", { name: "読み取り中の権限取り消しを試す" })
		.press("Enter");
	await expect(region).toHaveAccessibleDescription(
		period + "読み取り中に権限が変更されました。",
	);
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
	await page
		.getByRole("dialog")
		.getByRole("button", { name: "閉じる" })
		.click();
	await expect(heart).toBeFocused();
	expect(await result(page).textContent()).toBe(before);
});

test("closing a read clears its result and returns to its metric without resetting the scenario", async ({
	page,
}) => {
	const scenario = page.getByLabel("確認用のシナリオ");
	const period = page.getByLabel("対象期間（2026年11月）");
	const close = result(page).getByRole("button", { name: "結果を閉じる" });
	await scenario.selectOption("ios-limited");
	await period.selectOption("2");
	await read(page, "歩数");
	await expect(result(page).getByRole("listitem")).toHaveText("11月2日：0歩");
	await close.focus();
	await page.keyboard.press("Enter");
	await expect(
		page.getByRole("button", { name: "歩数の利用目的" }),
	).toBeFocused();
	await expect(result(page)).toHaveCount(0);
	await expect(page.getByText("11月2日：0歩", { exact: true })).toHaveCount(0);
	await expect(period).toHaveValue("2");
	await read(page, "歩数");
	await result(page)
		.getByRole("button", { name: "空の読み取り結果で更新する（見本）" })
		.click();
	await close.click();
	await read(page, "歩数");
	await expect(result(page).getByRole("listitem")).toHaveCount(0);
	await expect(result(page)).toContainText(
		"この期間に表示できるデータはありません",
	);

	await scenario.selectOption("android-both");
	await period.selectOption("3");
	await read(page, "心拍数");
	await result(page)
		.getByRole("button", { name: "読み取り中の権限取り消しを試す" })
		.click();
	await close.click();
	await expect(
		page.getByRole("button", { name: "心拍数の利用目的" }),
	).toBeFocused();
	await read(page, "心拍数");
	await expect(result(page).getByRole("listitem")).toHaveCount(0);
	await expect(result(page)).toContainText("読み取り権限が必要です");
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
		await result(page)
			.getByRole("button", { name: "もう一度読み取る（見本）" })
			.click();
		await expect(result(page)).toContainText("再読み取り済み");
		await expect(result(page).getByRole("listitem")).toHaveCount(0);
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

test("an empty iOS refresh replaces only the selected metric's records", async ({
	page,
}) => {
	const scenario = page.getByLabel("確認用のシナリオ");
	const period = page.getByLabel("対象期間（2026年11月）");
	for (const [metric, other] of [
		["歩数", "心拍数"],
		["心拍数", "歩数"],
	] as const) {
		await scenario.selectOption("ios-limited");
		await read(page, metric);
		const original = await result(page).getByRole("listitem").allTextContents();
		expect(original.length).toBeGreaterThan(0);
		await result(page)
			.getByRole("button", { name: "空の読み取り結果で更新する（見本）" })
			.click();
		await expect(result(page)).toBeFocused();
		await expect(result(page).getByRole("listitem")).toHaveCount(0);
		await expect(result(page)).toContainText(
			"この期間に表示できるデータはありません",
		);
		await period.selectOption("1");
		await read(page, metric);
		await result(page)
			.getByRole("button", { name: "もう一度読み取る（見本）" })
			.click();
		await expect(result(page)).toContainText("再読み取り済み");
		await expect(result(page).getByRole("listitem")).toHaveCount(0);
		await period.selectOption("3");
		await read(page, other);
		await expect(result(page).getByRole("listitem")).toHaveCount(1);
		await read(page, metric);
		await expect(result(page).getByRole("listitem")).toHaveCount(0);
		await scenario.selectOption("ios-empty");
		await read(page, metric);
		const neutral = await result(page).textContent();
		await scenario.selectOption("ios-limited");
		await read(page, metric);
		await result(page)
			.getByRole("button", { name: "空の読み取り結果で更新する（見本）" })
			.click();
		expect(await result(page).textContent()).toBe(neutral);
		await result(page)
			.getByRole("button", { name: "もう一度読み取る（見本）" })
			.click();
		await expect(result(page)).toBeFocused();
		await expect(result(page).getByRole("listitem")).toHaveText(
			original.slice(-1),
		);
		await scenario.selectOption("ios-empty");
		await period.selectOption("all");
	}
});

test("an iOS refresh changes only the dates included in that read", async ({
	page,
}) => {
	const period = page.getByLabel("対象期間（2026年11月）");
	const clear = result(page).getByRole("button", {
		name: "空の読み取り結果で更新する（見本）",
	});
	const retry = result(page).getByRole("button", {
		name: "もう一度読み取る（見本）",
	});
	const rows = result(page).getByRole("listitem");
	await page.getByLabel("確認用のシナリオ").selectOption("ios-limited");
	await period.selectOption("2");
	await read(page, "歩数");
	await clear.click();
	await period.selectOption("all");
	await read(page, "歩数");
	await expect(rows).toHaveText(["11月3日：600歩"]);
	await clear.click();
	await period.selectOption("2");
	await read(page, "歩数");
	await retry.click();
	await period.selectOption("all");
	await read(page, "歩数");
	await expect(rows).toHaveText(["11月2日：0歩"]);
	await expect(retry).toBeVisible();
	await retry.click();
	await expect(rows).toHaveText(["11月2日：0歩", "11月3日：600歩"]);
	await expect(result(page)).toContainText("再読み取り済み");
	await retry.click();
	await expect(rows).toHaveText(["11月2日：0歩", "11月3日：600歩"]);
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

test("Android offers a separate purpose and access decision only for the missing metric", async ({
	page,
}) => {
	const scenario = page.getByLabel("確認用のシナリオ");
	await scenario.selectOption("android-steps");
	await read(page, "歩数");
	await result(page)
		.getByRole("button", { name: "読み取り中の権限取り消しを試す" })
		.click();

	await read(page, "心拍数");
	const ask = result(page).getByRole("button", {
		name: "心拍数の読み取り許可を試す",
	});
	const dialog = page.getByRole("dialog", {
		name: "心拍数の読み取り許可（見本）",
	});
	for (const dismiss of ["Escape", "button"]) {
		await ask.click();
		await expect(dialog).toContainText(
			"選んだ期間に記録された心拍数を、この端末で確認するため",
		);
		const decline = dialog.getByRole("button", { name: "今は許可しない" });
		await expect(decline).toBeFocused();
		if (dismiss === "Escape") await page.keyboard.press("Escape");
		else await decline.click();
		await expect(ask).toBeFocused();
		await expect(result(page).getByRole("listitem")).toHaveCount(0);
	}
	await ask.click();
	await dialog.getByRole("button", { name: "心拍数だけ許可する" }).click();
	await expect(result(page)).toBeFocused();
	await expect(result(page).getByRole("listitem")).toHaveCount(0);
	await result(page)
		.getByRole("button", { name: "架空の心拍数を表示" })
		.click();
	await expect(result(page).getByRole("listitem")).toHaveText([
		"11月3日：72回/分",
	]);
	await read(page, "歩数");
	await expect(result(page)).toContainText("歩数を読み取るには");
	await read(page, "心拍数");
	await expect(result(page).getByRole("listitem")).toHaveCount(1);

	await scenario.selectOption("ios-withheld");
	await read(page, "心拍数");
	await expect(ask).toHaveCount(0);
	await expect(
		result(page).getByRole("button", { name: "もう一度読み取る（見本）" }),
	).toBeVisible();
	await scenario.selectOption("android-steps");
	await read(page, "心拍数");
	await expect(ask).toBeVisible();
});

test("date selection clears the last read and keeps Android access separate from empty data", async ({
	page,
}) => {
	const period = page.getByLabel("対象期間（2026年11月）");
	const scenario = page.getByLabel("確認用のシナリオ");
	for (const fixture of ["ios-limited", "android-both"]) {
		await scenario.selectOption(fixture);
		for (const [day, metric, expected] of [
			["1", "歩数", []],
			["2", "歩数", ["11月2日：0歩"]],
			["3", "心拍数", ["11月3日：72回/分"]],
			["2", "心拍数", []],
		] as const) {
			await period.selectOption(day);
			await expect(result(page)).toHaveCount(0);
			await read(page, metric);
			await expect(result(page)).toContainText(`対象期間：2026年11月${day}日`);
			await expect(result(page).getByRole("listitem")).toHaveText([
				...expected,
			]);
			if (!expected.length)
				await expect(result(page)).toContainText(
					"この期間に表示できるデータはありません",
				);
		}
	}
	await result(page)
		.getByRole("button", { name: "読み取り中の権限取り消しを試す" })
		.click();
	await period.selectOption("3");
	await read(page, "心拍数");
	await expect(result(page)).toContainText("心拍数を読み取るには");
	await expect(result(page).getByRole("listitem")).toHaveCount(0);
	await read(page, "歩数");
	await expect(result(page).getByRole("listitem")).toHaveText([
		"11月3日：600歩",
	]);
	await page.reload();
	await expect(period).toHaveValue("all");
	await expect(result(page)).toHaveCount(0);
});

test("starting without Android access lets either metric be the first grant", async ({
	page,
}) => {
	const scenario = page.getByLabel("確認用のシナリオ");
	for (const [metric, other] of [
		["歩数", "心拍数"],
		["心拍数", "歩数"],
	] as const) {
		await scenario.selectOption("android-both");
		await scenario.selectOption("android-none");
		for (const choice of [other, metric]) {
			await read(page, choice);
			await expect(result(page)).toContainText(`${choice}を読み取るには`);
			await expect(result(page).getByRole("listitem")).toHaveCount(0);
		}
		await result(page)
			.getByRole("button", { name: `${metric}の読み取り許可を試す` })
			.click();
		await page.getByRole("button", { name: `${metric}だけ許可する` }).click();
		await expect(result(page).getByRole("listitem")).toHaveCount(0);
		await result(page)
			.getByRole("button", { name: `架空の${metric}を表示` })
			.click();
		await expect(result(page).getByRole("listitem")).toHaveCount(
			metric === "歩数" ? 2 : 1,
		);
		await read(page, other);
		await expect(result(page)).toContainText(`${other}を読み取るには`);
	}
});

test("the Android scenario shows current simulated grants independently of its starting label", async ({
	page,
}) => {
	const scenario = page.getByLabel("確認用のシナリオ");
	const summary = page.getByText(/^現在の読み取り許可（見本）：/);
	const allow = async (metric: "歩数" | "心拍数") => {
		await read(page, metric);
		await result(page)
			.getByRole("button", { name: `${metric}の読み取り許可を試す` })
			.click();
		await page.getByRole("button", { name: `${metric}だけ許可する` }).click();
	};

	await expect(summary).toHaveCount(0);
	await scenario.selectOption("android-none");
	await expect(summary).toBeVisible();
	await expect(summary).toHaveText("現在の読み取り許可（見本）：なし");
	await read(page, "心拍数");
	await result(page)
		.getByRole("button", { name: "心拍数の読み取り許可を試す" })
		.click();
	await page.getByRole("button", { name: "今は許可しない" }).click();
	await expect(summary).toHaveText("現在の読み取り許可（見本）：なし");
	await allow("心拍数");
	await expect(summary).toHaveText("現在の読み取り許可（見本）：心拍数");
	await allow("歩数");
	await expect(summary).toHaveText("現在の読み取り許可（見本）：歩数・心拍数");
	await expect(result(page).getByRole("listitem")).toHaveCount(0);
	await read(page, "心拍数");
	await result(page)
		.getByRole("button", { name: "読み取り中の権限取り消しを試す" })
		.click();
	await result(page).getByRole("button", { name: "結果を閉じる" }).click();
	await page.getByLabel("対象期間（2026年11月）").selectOption("2");
	await expect(summary).toHaveText("現在の読み取り許可（見本）：歩数");
	await scenario.selectOption("ios-withheld");
	await expect(summary).toHaveCount(0);
	await scenario.selectOption("android-both");
	await expect(summary).toHaveText("現在の読み取り許可（見本）：歩数・心拍数");
	await page.reload();
	await expect(summary).toHaveCount(0);
});

test("a manual pause clears results and requires another explicit read after return", async ({
	page,
}) => {
	await page.getByLabel("確認用のシナリオ").selectOption("ios-limited");
	await page.getByLabel("対象期間（2026年11月）").selectOption("2");
	await read(page, "歩数");
	await expect(result(page)).toContainText("11月2日：0歩");
	await page.getByRole("button", { name: "表示を一時停止する" }).click();
	const resume = page.getByRole("button", { name: "見本を再開する" });
	await expect(resume).toBeFocused();
	await expect(page.locator("#observations")).toBeEmpty();
	await expect(page.locator("#read-actions")).toBeEmpty();
	await expect(page.locator("#read-period")).toBeEmpty();
	await expect(page.locator("#exercise")).toBeHidden();
	await resume.press("Enter");
	await expect(page.locator("#fixture")).toBeFocused();
	await expect(page.locator("#period")).toHaveValue("2");
	await expect(result(page)).toHaveCount(0);
	await read(page, "歩数");
	await expect(result(page)).toContainText("11月2日：0歩");
});

test("leaving during a simulated Android grant cancels it without revoking prior access", async ({
	page,
}) => {
	await page.getByLabel("確認用のシナリオ").selectOption("android-steps");
	await read(page, "心拍数");
	await page
		.getByRole("button", { name: "心拍数の読み取り許可を試す" })
		.click();
	await expect(page.getByRole("dialog")).toBeVisible();
	await page.evaluate(() => {
		window.dispatchEvent(
			new PageTransitionEvent("pagehide", { persisted: true }),
		);
		window.dispatchEvent(
			new PageTransitionEvent("pageshow", { persisted: true }),
		);
		document.getElementById("grant")?.click();
	});
	await expect(page.getByRole("dialog")).toHaveCount(0);
	await expect(page.locator("#access-title")).toBeEmpty();
	await expect(page.locator("#current-grants")).toBeHidden();
	await page.getByRole("button", { name: "見本を再開する" }).click();
	await expect(result(page)).toHaveCount(0);
	await read(page, "心拍数");
	await expect(result(page)).toContainText("読み取り権限が必要");
	await read(page, "歩数");
	await expect(result(page)).toContainText("600歩");
});

test("a hidden tab dismisses a purpose sheet and cannot read or resume in the background", async ({
	page,
}) => {
	await page.getByLabel("確認用のシナリオ").selectOption("ios-limited");
	await read(page, "歩数");
	await page.getByRole("button", { name: "心拍数の利用目的" }).click();
	await page.evaluate(() => {
		Object.defineProperty(document, "hidden", {
			configurable: true,
			value: true,
		});
		document.dispatchEvent(new Event("visibilitychange"));
		document.getElementById("resume")?.click();
		document
			.querySelector<HTMLButtonElement>('[data-read="heart-rate"]')
			?.click();
		Reflect.deleteProperty(document, "hidden");
		document.dispatchEvent(new Event("visibilitychange"));
	});
	await expect(page.getByRole("dialog")).toHaveCount(0);
	await expect(page.locator("#observations")).toBeEmpty();
	await expect(page.locator("#resume")).toBeFocused();
	await page.locator("#resume").click();
	await expect(result(page)).toHaveCount(0);
	await read(page, "心拍数");
	await expect(result(page)).toContainText("72回/分");
});
