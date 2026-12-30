import { expect, type Page, test } from "@playwright/test";

const prototype = new URL(
	"../../../docs/prototypes/wellness-purpose.html",
	import.meta.url,
).href;
const result = (page: Page) => page.getByRole("region");

const choice = (page: Page, value: string) =>
	page.locator('input[type="radio"][value="' + value + '"]');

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
	const region = result(page);
	await choice(page, "ios-limited").check();
	await choice(page, "2").check();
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

	await choice(page, "android-none").check();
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
	const close = result(page).getByRole("button", { name: "結果を閉じる" });
	await choice(page, "ios-limited").check();
	await choice(page, "2").check();
	await read(page, "歩数");
	await expect(result(page).getByRole("listitem")).toHaveText("11月2日：0歩");
	await close.focus();
	await page.keyboard.press("Enter");
	await expect(
		page.getByRole("button", { name: "歩数の利用目的" }),
	).toBeFocused();
	await expect(result(page)).toHaveCount(0);
	await expect(page.getByText("11月2日：0歩", { exact: true })).toHaveCount(0);
	await expect(choice(page, "2")).toBeChecked();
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

	await choice(page, "android-both").check();
	await choice(page, "3").check();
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
		await choice(page, "ios-empty").check();
		await read(page, metric);
		const empty = await result(page).textContent();
		await expect(result(page)).toContainText(
			"この期間に表示できるデータはありません",
		);
		await expect(result(page).getByRole("listitem")).toHaveCount(0);
		await choice(page, "ios-withheld").check();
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
	await choice(page, "ios-limited").check();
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
	for (const [metric, other] of [
		["歩数", "心拍数"],
		["心拍数", "歩数"],
	] as const) {
		await choice(page, "ios-limited").check();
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
		await choice(page, "1").check();
		await read(page, metric);
		await result(page)
			.getByRole("button", { name: "もう一度読み取る（見本）" })
			.click();
		await expect(result(page)).toContainText("再読み取り済み");
		await expect(result(page).getByRole("listitem")).toHaveCount(0);
		await choice(page, "3").check();
		await read(page, other);
		await expect(result(page).getByRole("listitem")).toHaveCount(1);
		await read(page, metric);
		await expect(result(page).getByRole("listitem")).toHaveCount(0);
		await choice(page, "ios-empty").check();
		await read(page, metric);
		const neutral = await result(page).textContent();
		await choice(page, "ios-limited").check();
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
		await choice(page, "ios-empty").check();
		await choice(page, "all").check();
	}
});

test("an iOS refresh changes only the dates included in that read", async ({
	page,
}) => {
	const clear = result(page).getByRole("button", {
		name: "空の読み取り結果で更新する（見本）",
	});
	const retry = result(page).getByRole("button", {
		name: "もう一度読み取る（見本）",
	});
	const rows = result(page).getByRole("listitem");
	await choice(page, "ios-limited").check();
	await choice(page, "2").check();
	await read(page, "歩数");
	await clear.click();
	await choice(page, "all").check();
	await read(page, "歩数");
	await expect(rows).toHaveText(["11月3日：600歩"]);
	await clear.click();
	await choice(page, "2").check();
	await read(page, "歩数");
	await retry.click();
	await choice(page, "all").check();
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
	await choice(page, "android-both").check();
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
	await choice(page, "android-steps").check();
	await read(page, "心拍数");
	await expect(result(page)).toContainText("心拍数を読み取るには");
	await expect(result(page).getByRole("listitem")).toHaveCount(0);
	await read(page, "歩数");
	await expect(result(page).getByRole("listitem")).toHaveCount(2);
	await page.reload();
	await expect(result(page)).toHaveCount(0);
	await expect(choice(page, "ios-empty")).toBeChecked();
});

test("Android offers a separate purpose and access decision only for the missing metric", async ({
	page,
}) => {
	await choice(page, "android-steps").check();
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

	await choice(page, "ios-withheld").check();
	await read(page, "心拍数");
	await expect(ask).toHaveCount(0);
	await expect(
		result(page).getByRole("button", { name: "もう一度読み取る（見本）" }),
	).toBeVisible();
	await choice(page, "android-steps").check();
	await read(page, "心拍数");
	await expect(ask).toBeVisible();
});

test("date selection clears the last read and keeps Android access separate from empty data", async ({
	page,
}) => {
	for (const fixture of ["ios-limited", "android-both"]) {
		await choice(page, fixture).check();
		for (const [day, metric, expected] of [
			["1", "歩数", []],
			["2", "歩数", ["11月2日：0歩"]],
			["3", "心拍数", ["11月3日：72回/分"]],
			["2", "心拍数", []],
		] as const) {
			await choice(page, day).check();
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
	await choice(page, "3").check();
	await read(page, "心拍数");
	await expect(result(page)).toContainText("心拍数を読み取るには");
	await expect(result(page).getByRole("listitem")).toHaveCount(0);
	await read(page, "歩数");
	await expect(result(page).getByRole("listitem")).toHaveText([
		"11月3日：600歩",
	]);
	await page.reload();
	await expect(choice(page, "all")).toBeChecked();
	await expect(result(page)).toHaveCount(0);
});

test("starting without Android access lets either metric be the first grant", async ({
	page,
}) => {
	for (const [metric, other] of [
		["歩数", "心拍数"],
		["心拍数", "歩数"],
	] as const) {
		await choice(page, "android-both").check();
		await choice(page, "android-none").check();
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
	const summary = page.getByText(/^現在の読み取り許可（見本）：/);
	const allow = async (metric: "歩数" | "心拍数") => {
		await read(page, metric);
		await result(page)
			.getByRole("button", { name: `${metric}の読み取り許可を試す` })
			.click();
		await page.getByRole("button", { name: `${metric}だけ許可する` }).click();
	};

	await expect(summary).toHaveCount(0);
	await choice(page, "android-none").check();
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
	await choice(page, "2").check();
	await expect(summary).toHaveText("現在の読み取り許可（見本）：歩数");
	await choice(page, "ios-withheld").check();
	await expect(summary).toHaveCount(0);
	await choice(page, "android-both").check();
	await expect(summary).toHaveText("現在の読み取り許可（見本）：歩数・心拍数");
	await page.reload();
	await expect(summary).toHaveCount(0);
});

test("a manual pause clears results and requires another explicit read after return", async ({
	page,
}) => {
	await choice(page, "ios-limited").check();
	await choice(page, "2").check();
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
	await expect(choice(page, "ios-limited")).toBeFocused();
	await expect(choice(page, "2")).toBeChecked();
	await expect(result(page)).toHaveCount(0);
	await read(page, "歩数");
	await expect(result(page)).toContainText("11月2日：0歩");
});

test("leaving during a simulated Android grant cancels it without revoking prior access", async ({
	page,
}) => {
	await choice(page, "android-steps").check();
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
	await choice(page, "ios-limited").check();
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

test("scenario and date labels wrap at double text size and keyboard changes clear the previous read", async ({
	page,
}) => {
	await page.setViewportSize({ width: 320, height: 720 });
	await page.evaluate(() => {
		document.documentElement.style.fontSize = "200%";
	});
	const scenarios = page.getByRole("group", { name: "確認用のシナリオ" });
	const dates = page.getByRole("group", { name: "対象期間（2026年11月）" });
	await expect(scenarios.getByRole("radio")).toHaveCount(6);
	await expect(dates.getByRole("radio")).toHaveCount(4);
	await expect(page.locator("#exercise label span")).toHaveCount(10);
	expect(
		await page
			.locator("#exercise label span")
			.evaluateAll((labels) =>
				labels.every(
					(label) =>
						label.clientWidth > 0 &&
						label.scrollWidth <= label.clientWidth &&
						label.scrollHeight <= label.clientHeight,
				),
			),
	).toBe(true);
	const limited = scenarios.getByRole("radio", { name: "iOS：一部の期間のみ" });
	await limited.check();
	const second = dates.getByRole("radio", { name: "11月2日" });
	await second.check();
	await read(page, "歩数");
	await expect(result(page)).toContainText("0歩");
	await second.press("ArrowRight");
	await expect(dates.getByRole("radio", { name: "11月3日" })).toBeChecked();
	await expect(result(page)).toHaveCount(0);
	await read(page, "歩数");
	await expect(result(page)).toContainText("600歩");
	await limited.press("ArrowDown");
	const none = scenarios.getByRole("radio", {
		name: "Android：どちらも未許可",
	});
	await expect(none).toBeChecked();
	await expect(none).toBeFocused();
	await expect(result(page)).toHaveCount(0);
	await expect(page.locator("#current-grants")).toContainText("なし");
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
		320,
	);
	await page.locator("#pause").click();
	const options = page.locator("#return-access label span");
	await expect(options).toHaveCount(2);
	expect(
		await options.evaluateAll((labels) =>
			labels.every(
				(label) =>
					label.clientWidth > 0 &&
					label.scrollWidth <= label.clientWidth &&
					label.scrollHeight <= label.clientHeight,
			),
		),
	).toBe(true);
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
		320,
	);
});

test("partial refresh replaces the previous result and counts a recorded zero as one day", async ({
	page,
}) => {
	await choice(page, "ios-limited").check();
	await read(page, "歩数");
	const range = result(page).locator(".coverage");
	await expect(range).toContainText("3日間のうち2日分を表示");
	await expect(range).toContainText("表示できる記録がない日：11月1日");
	const refresh = page.getByRole("button", {
		name: "一部の記録だけで更新する（見本）",
	});
	await refresh.press("Enter");
	await expect(result(page)).toBeFocused();
	await expect(result(page)).toHaveAccessibleDescription(
		/3日間のうち1日分を表示.*11月1日、11月3日.*11月2日：0歩/,
	);
	await expect(result(page).getByRole("listitem")).toHaveText(["11月2日：0歩"]);
	await expect(result(page)).not.toContainText("600歩");
	await expect(refresh).toHaveCount(0);
	await read(page, "心拍数");
	await expect(range).toContainText("11月1日、11月2日");
	await expect(result(page).getByRole("listitem")).toHaveText(
		"11月3日：72回/分",
	);
	await read(page, "歩数");
	await expect(range).toContainText("11月1日、11月3日");
	await result(page)
		.getByRole("button", { name: "もう一度読み取る（見本）" })
		.click();
	await expect(range).toContainText("2日分");
	await expect(result(page).getByRole("listitem")).toHaveText([
		"11月2日：0歩",
		"11月3日：600歩",
	]);
	await result(page)
		.getByRole("button", { name: "空の読み取り結果で更新する（見本）" })
		.click();
	await expect(page.locator(".coverage")).toHaveCount(0);
});

test("coverage clears on date change, access loss and pause, including at double text size", async ({
	page,
}) => {
	await page.setViewportSize({ width: 320, height: 840 });
	await page.evaluate(() => {
		document.documentElement.style.fontSize = "200%";
	});
	await choice(page, "android-both").check();
	await read(page, "歩数");
	const coverage = page.locator(".coverage");
	await expect(coverage).toContainText("2日分");
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
		320,
	);
	await expect(
		page.getByRole("button", { name: "一部の記録だけで更新する（見本）" }),
	).toHaveCount(0);
	await result(page)
		.getByRole("button", { name: "読み取り中の権限取り消しを試す" })
		.click();
	await expect(coverage).toHaveCount(0);
	await read(page, "心拍数");
	await expect(coverage).toContainText("1日分");
	await choice(page, "3").check();
	await read(page, "心拍数");
	await expect(coverage).toHaveCount(0);
	await choice(page, "all").check();
	await read(page, "心拍数");
	await expect(coverage).toBeVisible();
	await page.evaluate(() => window.dispatchEvent(new Event("pagehide")));
	await expect(coverage).toHaveCount(0);
});

test("returning after losing one Android grant keeps the date and requires an explicit new read", async ({
	page,
}) => {
	await choice(page, "android-both").check();
	await choice(page, "3").check();
	await read(page, "歩数");
	await page.locator("#pause").click();
	const steps = page.getByRole("combobox", { name: "歩数" });
	await expect(steps).toHaveValue("keep");
	await expect(page.locator("#observations")).toBeEmpty();
	await expect(page.locator("#current-grants")).toBeHidden();
	await steps.selectOption("revoke");
	await expect(steps).toHaveValue("revoke");
	await page.locator("#resume").press("Enter");
	await expect(choice(page, "android-both")).toBeFocused();
	await expect(choice(page, "3")).toBeChecked();
	await expect(page.locator("#current-grants")).toHaveText(
		"現在の読み取り許可（見本）：心拍数",
	);
	await expect(result(page)).toHaveCount(0);
	await read(page, "歩数");
	await expect(result(page)).toContainText("読み取り権限が必要");
	await expect(result(page)).not.toContainText("600歩");
	await read(page, "心拍数");
	await expect(result(page)).toContainText("72回/分");
	await page.locator("#pause").click();
	await expect(steps).toHaveValue("keep");
	await steps.selectOption("revoke");
	await page.getByRole("combobox", { name: "心拍数" }).selectOption("revoke");
	await page.locator("#resume").click();
	await expect(page.locator("#current-grants")).toHaveText(
		"現在の読み取り許可（見本）：なし",
	);
	await read(page, "心拍数");
	await expect(result(page)).toContainText("読み取り権限が必要");
});

test("pending grant changes are discarded on leaving and do not appear for iOS", async ({
	page,
}) => {
	await choice(page, "android-steps").check();
	await page.locator("#pause").click();
	const inputs = page.getByRole("combobox");
	await expect(inputs).toHaveCount(2);
	await inputs.first().selectOption("revoke");
	await inputs.last().selectOption("allow");
	await page.evaluate(() => {
		window.dispatchEvent(
			new PageTransitionEvent("pagehide", { persisted: true }),
		);
		window.dispatchEvent(
			new PageTransitionEvent("pageshow", { persisted: true }),
		);
	});
	await expect(inputs.first()).toHaveValue("keep");
	await expect(inputs.last()).toHaveValue("keep");
	await page.locator("#resume").click();
	await expect(page.locator("#current-grants")).toHaveText(
		"現在の読み取り許可（見本）：歩数",
	);
	await choice(page, "ios-limited").check();
	await page.locator("#pause").click();
	await expect(inputs).toHaveCount(0);
	await page.locator("#resume").click();
	await expect(result(page)).toHaveCount(0);
});

test("an Android return can swap grants without releasing a held reply or reading a new metric", async ({
	page,
}) => {
	await page.setViewportSize({ width: 320, height: 680 });
	await page.addStyleTag({ content: "html {font-size:200% !important}" });
	await choice(page, "android-steps").check();
	await choice(page, "3").check();
	await read(page, "歩数");
	await page
		.getByRole("button", { name: "次の読み取り結果を保留する（見本）" })
		.click();
	await expect(page.locator("#deliver")).toBeVisible();
	await page.locator("#pause").click();
	const steps = page.getByRole("combobox", { name: "歩数" });
	const heart = page.getByRole("combobox", { name: "心拍数" });
	await expect(steps).toHaveValue("keep");
	await expect(heart).toHaveValue("keep");
	await steps.selectOption("revoke");
	await heart.selectOption("allow");
	await expect(page.locator("#current-grants")).toBeHidden();
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
		320,
	);
	await page.locator("#resume").press("Enter");
	await expect(choice(page, "android-steps")).toBeFocused();
	await expect(choice(page, "3")).toBeChecked();
	await expect(page.locator("#current-grants")).toHaveText(
		"現在の読み取り許可（見本）：心拍数",
	);
	await expect(page.locator("#deliver")).toBeHidden();
	await expect(page.locator("#observations")).toBeEmpty();
	await expect(result(page)).toHaveCount(0);
	await read(page, "歩数");
	await expect(result(page)).toContainText("読み取り権限が必要");
	await read(page, "心拍数");
	await expect(result(page)).toContainText("72回/分");
	await page.locator("#pause").click();
	await expect(steps).toHaveValue("keep");
	await expect(heart).toHaveValue("keep");
	await steps.selectOption("allow");
	await page.locator("#resume").click();
	await expect(page.locator("#current-grants")).toHaveText(
		"現在の読み取り許可（見本）：歩数・心拍数",
	);
	await expect(result(page)).toHaveCount(0);
	await read(page, "歩数");
	await expect(result(page)).toContainText("600歩");
});

test("only the current delayed read can publish and a date round trip still invalidates it", async ({
	page,
}) => {
	await page.setViewportSize({ width: 320, height: 680 });
	await page.addStyleTag({ content: "html {font-size:200% !important}" });
	await choice(page, "ios-limited").check();
	const hold = page
		.locator("#read-actions")
		.getByRole("button", { name: "次の読み取り結果を保留する（見本）" });
	const deliver = page.locator("#deliver");
	await read(page, "歩数");
	await hold.press("Enter");
	await expect(deliver).toBeFocused();
	await expect(page.locator("#observations")).toBeEmpty();
	await deliver.press("Enter");
	await expect(result(page)).toBeFocused();
	await expect(result(page)).toContainText("0歩");
	await hold.click();
	await choice(page, "1").check();
	await choice(page, "all").check();
	await deliver.click();
	await expect(page.locator("#delivery-notice")).toBeFocused();
	await expect(page.locator("#observations")).toBeEmpty();
	await read(page, "歩数");
	await hold.click();
	await read(page, "心拍数");
	await deliver.click();
	await expect(result(page)).toContainText("72回/分");
	await expect(result(page)).not.toContainText("600歩");
	await expect(page.locator("#delivery-notice")).toContainText("以前の結果");
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
		320,
	);
});

test("a delayed result cannot overwrite a newer permission warning or survive a private return", async ({
	page,
}) => {
	const hold = page
		.locator("#read-actions")
		.getByRole("button", { name: "次の読み取り結果を保留する（見本）" });
	const deliver = page.locator("#deliver");
	await choice(page, "android-both").check();
	await read(page, "歩数");
	await hold.click();
	await read(page, "歩数");
	await page
		.getByRole("button", { name: "読み取り中の権限取り消しを試す" })
		.click();
	await deliver.click();
	await expect(result(page)).toContainText("権限が変更されました");
	await expect(result(page)).not.toContainText("600歩");
	await read(page, "心拍数");
	await hold.click();
	await page.locator("#pause").click();
	await page.locator("#resume").click();
	await expect(deliver).toBeHidden();
	await expect(page.locator("#delivery-notice")).toBeEmpty();
	await expect(page.locator("#observations")).toBeEmpty();
	await read(page, "心拍数");
	await hold.click();
	await choice(page, "ios-limited").check();
	await expect(deliver).toBeHidden();
	await expect(page.locator("#observations")).toBeEmpty();
});

test("restoring an Android grant cannot authorize a response held before revocation", async ({
	page,
}) => {
	await page.setViewportSize({ width: 320, height: 680 });
	await page.addStyleTag({ content: "html {font-size:200% !important}" });
	await choice(page, "android-both").check();
	await read(page, "歩数");
	await page
		.getByRole("button", { name: "次の読み取り結果を保留する（見本）" })
		.click();
	const revoke = page.getByRole("button", {
		name: "保留中に歩数の許可を取り消す（見本）",
	});
	await revoke.press("Enter");
	await expect(result(page)).toBeFocused();
	await expect(result(page)).toContainText("権限が変更されました");
	await expect(page.locator("#current-grants")).toHaveText(
		"現在の読み取り許可（見本）：心拍数",
	);
	await expect(revoke).toHaveCount(0);
	await page.getByRole("button", { name: "歩数の読み取り許可を試す" }).click();
	await page.getByRole("button", { name: "歩数だけ許可する" }).click();
	await page.locator("#deliver").click();
	await expect(page.locator("#delivery-notice")).toContainText("以前の結果");
	await expect(result(page)).not.toContainText("600歩");
	await expect(result(page).getByRole("list")).toHaveCount(0);
	await result(page).getByRole("button", { name: "架空の歩数を表示" }).click();
	await expect(result(page)).toContainText("600歩");
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
		320,
	);
});

test("only the active Android request offers a simulated revocation", async ({
	page,
}) => {
	const hold = page.getByRole("button", {
		name: "次の読み取り結果を保留する（見本）",
	});
	const actions = page.locator("#held-actions");
	await choice(page, "android-both").check();
	await read(page, "心拍数");
	await hold.click();
	await expect(actions).toContainText("心拍数");
	await choice(page, "3").check();
	await expect(actions).toBeEmpty();
	await read(page, "心拍数");
	await hold.click();
	await read(page, "歩数");
	await expect(actions).toBeEmpty();
	await choice(page, "ios-limited").check();
	await read(page, "歩数");
	await hold.click();
	await expect(actions).not.toContainText("取り消す");
	await expect(actions.getByRole("button")).toHaveCount(2);
});

const holdRead = "次の読み取り結果を保留する（見本）";
const timeoutRead = "待ち時間を過ぎた場合を試す（見本）";
const retryRead = "同じ期間で読み直す（見本）";

for (const scenario of [
	"ios-limited",
	"android-steps",
	"ios-empty",
	"ios-withheld",
]) {
	test(`a timed-out read leaves access alone and the late result cannot replace the retry for ${scenario}`, async ({
		page,
	}) => {
		await choice(page, scenario).check();
		await choice(page, "2").check();
		const grants = page.locator("#current-grants");
		const original = await grants.textContent();
		await read(page, "歩数");
		const expected =
			scenario === "ios-limited" || scenario === "android-steps"
				? "11月2日：0歩"
				: "この期間に表示できるデータはありません";
		await expect(page.locator("#observations")).toHaveText(expected);
		await page.getByRole("button", { name: holdRead }).press("Enter");
		await page.getByRole("button", { name: timeoutRead }).press("Enter");
		const region = result(page);
		await expect(region).toBeFocused();
		await expect(region).toHaveAccessibleDescription(
			"対象期間：2026年11月2日 時間内に読み取りが完了しませんでした。記録の有無は確認できません。",
		);
		await expect(region).not.toContainText(expected);
		await expect(region.getByRole("button", { name: /許可/ })).toHaveCount(0);
		await region.getByRole("button", { name: retryRead }).press("Enter");
		await expect(region).toBeFocused();
		await expect(page.locator("#observations")).toHaveText(expected);
		await page.locator("#deliver").click();
		await expect(page.locator("#delivery-notice")).toContainText("以前の結果");
		await expect(page.locator("#observations")).toHaveText(expected);
		expect(await grants.textContent()).toEqual(original);
	});
}

test("a timeout clears coverage and a changed date or pause cancels the retry", async ({
	page,
}) => {
	await choice(page, "ios-limited").check();
	for (const leave of ["date", "pause"]) {
		await read(page, "歩数");
		await page.getByRole("button", { name: holdRead }).click();
		await page.getByRole("button", { name: timeoutRead }).click();
		await expect(page.locator(".coverage")).toHaveCount(0);
		const button = page.getByRole("button", { name: retryRead });
		await expect(button).toBeVisible();
		const stale = await button.elementHandle();
		if (leave === "date") await choice(page, "3").check();
		else {
			await page.locator("#pause").click();
			await page.locator("#resume").click();
		}
		await stale.evaluate((element) => (element as HTMLButtonElement).click());
		await expect(button).toHaveCount(0);
		await expect(page.locator("#observations")).toBeEmpty();
		await expect(page.locator("#result")).toBeHidden();
	}
});

for (const scenario of ["ios-limited", "android-both"]) {
	test(`canceling a held read preserves the period and ignores late replies on ${scenario}`, async ({
		page,
	}) => {
		await page.setViewportSize({ width: 320, height: 780 });
		await choice(page, scenario).check();
		await choice(page, "2").check();
		const grants = page.locator("#current-grants");
		const original = await grants.textContent();
		const cancel = page.getByRole("button", {
			name: "読み取りを中止する（見本）",
		});
		const notice = page.locator("#delivery-notice");
		await read(page, "歩数");
		await page.getByRole("button", { name: holdRead }).click();
		const old = await cancel.elementHandle();
		await cancel.press("Enter");
		await expect(notice).toBeFocused();
		await expect(notice).toContainText("読み取りを中止しました");
		await expect(page.locator("#held-actions")).toBeEmpty();
		await expect(result(page)).toHaveCount(0);
		await expect(page.locator("#observations")).toBeEmpty();
		await expect(choice(page, "2")).toBeChecked();
		expect(await grants.textContent()).toEqual(original);
		expect(
			await page.evaluate(() => document.documentElement.scrollWidth),
		).toBe(320);
		await read(page, "歩数");
		await page.locator("#deliver").click();
		await expect(notice).toContainText("以前の結果");
		await expect(page.locator("#observations")).toHaveText("11月2日：0歩");
		await page.getByRole("button", { name: holdRead }).click();
		await old.evaluate((el) => (el as HTMLButtonElement).click());
		await expect(cancel).toBeVisible();
		await page.locator("#deliver").click();
		await expect(page.locator("#observations")).toHaveText("11月2日：0歩");
		await expect(cancel).toHaveCount(0);
		expect(await grants.textContent()).toEqual(original);
	});
}

for (const stage of ["showing", "holding", "paused"]) {
	test(
		"restart clears the " +
			stage +
			" exercise and returns focus to the initial scenario",
		async ({ page }) => {
			await page.setViewportSize({ width: 320, height: 780 });
			await choice(page, "android-both").check();
			await choice(page, "3").check();
			await read(page, "心拍数");
			await expect(page.locator("#observations")).toContainText("72回/分");
			if (stage !== "showing")
				await page.getByRole("button", { name: holdRead }).click();
			if (stage === "paused") {
				await page.locator("#pause").click();
				await page.locator('[data-metric="steps"]').selectOption("allow");
				await page.locator('[data-metric="heart-rate"]').selectOption("revoke");
			}
			await page
				.getByRole("button", { name: "見本を最初からやり直す" })
				.press("Enter");
			await expect(choice(page, "ios-empty")).toBeFocused();
			await expect(choice(page, "ios-empty")).toBeChecked();
			await expect(choice(page, "all")).toBeChecked();
			await expect(page.locator("#paused")).toBeHidden();
			await expect(page.locator("#delayed")).toBeHidden();
			await expect(page.locator("#result")).toBeHidden();
			for (const id of [
				"observations",
				"current-grants",
				"held-actions",
				"delivery-notice",
				"read-actions",
				"read-period",
				"access-title",
				"grant",
			])
				await expect(page.locator("#" + id)).toBeEmpty();
			for (const metric of ["steps", "heart-rate"])
				await expect(
					page.locator('[data-metric="' + metric + '"]'),
				).toHaveValue("keep");
			expect(
				await page.evaluate(() => document.documentElement.scrollWidth),
			).toBe(320);
			await page
				.locator("#deliver")
				.evaluate((el) => (el as HTMLButtonElement).click());
			await page
				.locator("#resume")
				.evaluate((el) => (el as HTMLButtonElement).click());
			await expect(result(page)).toHaveCount(0);
			await read(page, "心拍数");
			await expect(page.locator("#observations")).toContainText(
				"表示できるデータはありません",
			);
			await choice(page, "android-none").check();
			await expect(page.locator("#current-grants")).toHaveText(
				"現在の読み取り許可（見本）：なし",
			);
		},
	);
}

async function holdTwo(page: Page, second: "歩数" | "心拍数") {
	await read(page, "歩数");
	await page.getByRole("button", { name: holdRead }).click();
	await read(page, second);
	await page.getByRole("button", { name: holdRead }).click();
	await expect(page.locator("#deliver")).toBeFocused();
	await expect(page.locator("#observations")).toBeEmpty();
}

for (const olderFirst of [true, false]) {
	test(`two held reads isolate their replies, older first = ${olderFirst}`, async ({ page }) => {
		await page.setViewportSize({ width: 320, height: 850 });
		await choice(page, "ios-limited").check();
		await holdTwo(page, "心拍数");
		await expect(page.locator("#deliver")).toHaveAccessibleName("最新の読み取り結果を受け取る（見本）");
		const previous = page.getByRole("button", { name: "前の読み取り結果を受け取る（見本）" });
		const current = page.locator("#deliver");
		const notice = page.locator("#delivery-notice");
		if (olderFirst) {
			await previous.press("Enter");
			await expect(notice).toBeFocused();
			await expect(notice).toContainText("新しい結果は保留中");
			await expect(page.getByRole("button", { name: timeoutRead })).toBeVisible();
			await expect(page.locator("#observations")).toBeEmpty();
		}
		await current.press("Enter");
		await expect(result(page)).toBeFocused();
		if (!olderFirst) {
			await previous.press("Enter");
			await expect(notice).toBeFocused();
			await expect(notice).toContainText("以前の結果");
		}
		await expect(result(page)).toContainText("72回/分");
		await expect(result(page)).not.toContainText("600歩");
		await expect(previous).toBeHidden();
		await expect(current).toBeHidden();
		expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
	});
}

test("the earlier response cannot revoke the newer read or restore access", async ({ page }) => {
	await choice(page, "android-steps").check();
	await choice(page, "2").check();
	await holdTwo(page, "歩数");
	await page.locator("#deliver-previous").click();
	await page.getByRole("button", { name: "保留中に歩数の許可を取り消す（見本）" }).click();
	await page.locator("#deliver").click();
	await expect(result(page)).toContainText("権限が変更");
	await expect(result(page)).not.toContainText("0歩");
	await expect(page.locator("#current-grants")).toContainText("なし");
});

test("pause, scenario change and restart remove both reply controls", async ({ page }) => {
	for (const exit of ["pause", "scenario", "restart"]) {
		await choice(page, "ios-limited").check();
		await holdTwo(page, "歩数");
		await expect(page.locator("#deliver-previous")).toBeVisible();
		if (exit === "scenario") await choice(page, "ios-empty").check();
		else await page.locator("#" + exit).click();
		if (exit === "pause") await page.locator("#resume").click();
		for (const id of ["deliver", "deliver-previous"]) {
			const button = page.locator("#" + id);
			await expect(button).toBeHidden();
			expect(await button.evaluate((node) => (node as HTMLButtonElement).onclick)).toBeNull();
		}
		await expect(page.locator("#delivery-notice")).toBeEmpty();
	}
});
