import { expect, type Page, test } from "@playwright/test";
import { readFileSync } from "node:fs";

const prototype = new URL(
	"../../../docs/prototypes/expense-recovery.html",
	import.meta.url,
);
const samples = JSON.parse(
	readFileSync(
		new URL(
			"../../../packages/domain/native-samples/expense-review-samples.json",
			import.meta.url,
		),
		"utf8",
	),
);
const button = (page: Page, name: string) =>
	page.getByRole("button", { name, exact: true });
const panel = (page: Page) => page.getByRole("region");
async function send(page: Page) {
	await button(page, "内容を確認しました").press("Enter");
	await expect(panel(page)).toBeFocused();
	await button(page, "送信を試す").press("Enter");
}
test.beforeEach(async ({ page, context }) => {
	await context.setOffline(true);
	await page.goto(prototype.href);
});

test("the offline example matches the bundled sample and cancels before any attempt", async ({
	page,
}) => {
	const sample = samples.cases.find(
		(row: { caseId: string }) =>
			row.caseId === "SYNTH-CASE-documented-consultation",
	);
	expect(sample.calculationStatus).toBe("ready_for_export");
	expect(sample.lines).toHaveLength(1);
	const item = sample.lines[0];
	const article = page.getByRole("article");
	for (const value of [
		sample.taxYear + "年分",
		sample.titleJa,
		item.lineId,
		samples.rulesVersion,
		...[item.amountJpy, item.reimbursedJpy, sample.eligibleAmountJpy].map(
			(amount) => amount.toLocaleString("ja-JP") + "円",
		),
	]) {
		await expect(article).toContainText(value);
	}
	await button(page, "内容を確認しました").click();
	await button(page, "キャンセル").click();
	await expect(panel(page)).toBeFocused();
	await expect(button(page, "送信を試す")).toHaveCount(0);
	await expect(page.locator("#counts")).toHaveText("送信操作 0回　照会 0回");
});

for (const scenario of ["accepted", "missing"]) {
	test(
		"lost response allows lookup only until resolved for " + scenario,
		async ({ page }) => {
			await page.setViewportSize({ width: 320, height: 720 });
			await page
				.getByRole("radio", {
					name:
						scenario === "accepted"
							? "受付後に応答が届かない"
							: "受付前に通信が切れる",
				})
				.check();
			await send(page);
			await expect(panel(page)).toHaveAccessibleName("受付状況は不明です");
			await expect(panel(page).getByRole("button")).toHaveCount(1);
			await button(page, "受付状況を照会").click();
			await expect(panel(page)).toBeFocused();
			await expect(panel(page)).toHaveAccessibleDescription(/まだ不明/);
			await expect(panel(page).getByRole("button")).toHaveCount(1);
			await expect(page.locator("#counts")).toHaveText(
				"送信操作 1回　照会 1回",
			);
			await button(page, "もう一度照会").click();
			if (scenario === "missing") {
				await expect(panel(page)).toHaveAccessibleName("受付記録はありません");
				await button(page, "明細に戻る").click();
				await expect(button(page, "送信を試す")).toHaveCount(0);
				await send(page);
			}
			await expect(panel(page)).toHaveAccessibleName("受付済みです");
			await expect(panel(page)).toHaveAccessibleDescription(/DEMO-001/);
			await expect(panel(page).getByRole("button")).toHaveCount(0);
			await expect(page.locator("#counts")).toHaveText(
				"送信操作 " + (scenario === "missing" ? 2 : 1) + "回　照会 2回",
			);
			expect(
				await page.evaluate(() => document.documentElement.scrollWidth),
			).toBe(320);
			await button(page, "見本をリセット").click();
			await expect(panel(page)).not.toContainText("DEMO-001");
			await expect(page.locator("#counts")).toHaveText(
				"送信操作 0回　照会 0回",
			);
		},
	);
}

test("changing scenarios discards confirmation and a rejection permits a reviewed retry", async ({
	page,
}) => {
	await button(page, "内容を確認しました").click();
	await page.getByRole("radio", { name: "受付先から断られる" }).check();
	await expect(button(page, "送信を試す")).toHaveCount(0);
	await send(page);
	await expect(panel(page)).toHaveAccessibleName("受け付けられませんでした");
	await button(page, "明細に戻る").click();
	await send(page);
	await expect(panel(page)).toHaveAccessibleName("受付済みです");
	await expect(page.locator("#counts")).toHaveText("送信操作 2回　照会 0回");
});

test("the full scenario labels wrap at double text size and arrow keys reset a pending confirmation", async ({
	page,
}) => {
	await page.setViewportSize({ width: 320, height: 720 });
	await page.evaluate(() => {
		document.documentElement.style.fontSize = "200%";
	});
	const scenarios = page.getByRole("group", { name: "通信のシナリオ" });
	const options = scenarios.getByRole("radio");
	await expect(options).toHaveCount(8);
	await expect(options.first()).toBeChecked();
	const labels = scenarios.locator("label span");
	await expect(labels).toHaveCount(8);
	for (const label of await labels.all()) {
		const fits = await label.evaluate(
			(el) =>
				el.scrollWidth <= el.clientWidth &&
				el.scrollHeight <= el.clientHeight &&
				el.clientHeight >= 1.9 * parseFloat(getComputedStyle(el).lineHeight),
		);
		expect(fits).toBe(true);
	}
	await button(page, "内容を確認しました").press("Enter");
	await expect(button(page, "送信を試す")).toBeVisible();
	await options.first().press("ArrowDown");
	await expect(options.nth(1)).toBeChecked();
	await expect(options.nth(1)).toBeFocused();
	await expect(button(page, "送信を試す")).toHaveCount(0);
	await expect(page.locator("#counts")).toHaveText("送信操作 0回　照会 0回");
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
		320,
	);
});

test("manual pause hides the exercise and discards an unsubmitted confirmation", async ({
	page,
}) => {
	await page.setViewportSize({ width: 320, height: 800 });
	await page.evaluate(() => {
		document.documentElement.style.fontSize = "200%";
	});
	const pause = button(page, "見本を一時停止");
	await expect(pause).toHaveAttribute("aria-keyshortcuts", "Escape");
	await expect
		.poll(() => page.evaluate(() => document.documentElement.scrollWidth))
		.toBe(320);
	await button(page, "内容を確認しました").press("Enter");
	const stale = await button(page, "送信を試す").elementHandle();
	await pause.press("Enter");
	const resume = button(page, "見本を再開する");
	await expect(resume).toBeFocused();
	await expect(page.locator("#exercise")).toBeHidden();
	await expect(page.getByRole("button")).toHaveText([
		"見本を再開する",
		"練習を消去",
	]);
	await expect(page.locator("body")).not.toHaveText(/12,000円/, {
		useInnerText: true,
	});
	await resume.press("Space");
	await stale?.evaluate((el) => (el as HTMLButtonElement).click());
	await expect(panel(page)).toBeFocused();
	await expect(button(page, "送信を試す")).toHaveCount(0);
	await expect(button(page, "内容を確認しました")).toBeVisible();
	await expect(page.locator("#counts")).toHaveText("送信操作 0回　照会 0回");
});

test("Escape hides a pending or recovered receipt without replaying a lookup", async ({
	page,
}) => {
	await send(page);
	await button(page, "受付状況を照会").press("Enter");
	const history = page.locator("#history");
	await history.locator("summary").press("Enter");
	for (const count of [1, 2]) {
		await page.keyboard.press("Escape");
		await page.keyboard.press("Escape");
		await expect(button(page, "見本を再開する")).toBeFocused();
		await expect(history).toBeHidden();
		await expect(page.locator("#counts")).toBeHidden();
		await button(page, "見本を再開する").press("Enter");
		await expect(panel(page)).toBeFocused();
		await expect(history).not.toHaveAttribute("open", "");
		await expect(page.locator("#events li")).toHaveCount(count + 1);
		await expect(page.locator("#counts")).toHaveText(
			`送信操作 1回　照会 ${count}回`,
		);
		await expect(button(page, "送信を試す")).toHaveCount(0);
		if (count === 1) await button(page, "もう一度照会").press("Enter");
	}
	await expect(panel(page)).toContainText("DEMO-001");
});

test("discard while paused clears the exercise without revealing old details or starting another send", async ({
	page,
}) => {
	await page.setViewportSize({ width: 320, height: 800 });
	await page.evaluate(() => {
		document.documentElement.style.fontSize = "200%";
	});
	for (const value of ["wrong-desk", "2025", "corrected", "B"])
		await page.locator(`input[value="${value}"]`).check();
	await send(page);
	await button(page, "受付状況を照会").click();
	await page.keyboard.press("Escape");
	await button(page, "練習を消去").press("Enter");
	await expect(button(page, "消去しない")).toBeFocused();
	await expect(page.locator("#exercise")).toBeHidden();
	await button(page, "消去する").press("Space");
	await expect(button(page, "新しい練習を始める")).toBeFocused();
	await expect(page.locator("#exercise")).toBeHidden();
	await expect(page.locator("#events")).toBeEmpty();
	await expect(page.locator("body")).not.toContainText(
		/SYNTH-|2025|窓口|送信操作|DEMO-/,
		{ useInnerText: true },
	);
	await page.evaluate(() => window.dispatchEvent(new Event("pagehide")));
	await button(page, "新しい練習を始める").press("Enter");
	await expect(panel(page)).toBeFocused();
	for (const value of ["accepted", "2024", "original", "A"])
		await expect(page.locator(`input[value="${value}"]`)).toBeChecked();
	await expect(page.locator("#counts")).toHaveText("送信操作 0回　照会 0回");
	await expect(page.locator("#history")).toBeHidden();
	await expect(button(page, "内容を確認しました")).toBeVisible();
	await expect
		.poll(() => page.evaluate(() => document.documentElement.scrollWidth))
		.toBe(320);
});

test("discard while paused can be cancelled and pagehide invalidates confirmation", async ({
	page,
}) => {
	await send(page);
	await page.keyboard.press("Escape");
	const clear = button(page, "練習を消去");
	for (const action of ["cancel", "escape", "leave"]) {
		await clear.press("Enter");
		if (action === "cancel") await button(page, "消去しない").press("Enter");
		else if (action === "escape") await page.keyboard.press("Escape");
		else
			await page.evaluate(() => {
				window.dispatchEvent(new Event("pagehide"));
				document.getElementById("discard-confirm")?.click();
			});
		await expect(page.locator("#exercise")).toBeHidden();
		await expect(button(page, "消去する")).toHaveCount(0);
		await expect(
			action === "leave" ? button(page, "見本を再開する") : clear,
		).toBeFocused();
	}
	await button(page, "見本を再開する").click();
	await expect(page.locator("#counts")).toHaveText("送信操作 1回　照会 0回");
	await expect(button(page, "受付状況を照会")).toBeVisible();
	await expect(page.locator("#events li")).toHaveCount(1);
});

test("leaving a confirmation requires fresh review and ignores a delayed send", async ({
	page,
}) => {
	await button(page, "内容を確認しました").click();
	await page.evaluate(() => {
		const stale = document.querySelector<HTMLButtonElement>("#actions button");
		if (!stale) throw new Error("Missing send action");
		Object.defineProperty(document, "hidden", {
			configurable: true,
			value: true,
		});
		document.dispatchEvent(new Event("visibilitychange"));
		stale.click();
		document.getElementById("resume")?.click();
		Reflect.deleteProperty(document, "hidden");
		document.dispatchEvent(new Event("visibilitychange"));
	});
	await expect(button(page, "見本を再開する")).toBeFocused();
	await expect(page.getByRole("article")).toHaveCount(0);
	await button(page, "見本を再開する").press("Enter");
	await expect(panel(page)).toBeFocused();
	await expect(button(page, "送信を試す")).toHaveCount(0);
	await expect(button(page, "内容を確認しました")).toBeVisible();
	await expect(page.locator("#counts")).toHaveText("送信操作 0回　照会 0回");
});

for (const scenario of ["accepted", "missing"]) {
	test(`resume requires a lookup and never repeats a send for ${scenario}`, async ({
		page,
	}) => {
		await page.setViewportSize({ width: 320, height: 720 });
		await page.locator(`input[value="${scenario}"]`).check();
		await send(page);
		const resume = async () => {
			await page.evaluate(() => {
				window.dispatchEvent(new Event("pagehide"));
				document.getElementById("reset")?.click();
				window.dispatchEvent(
					new PageTransitionEvent("pageshow", { persisted: true }),
				);
			});
			await expect(page.locator("body")).not.toContainText(
				/SYNTH-|12,000|DEMO-001|送信操作/,
				{ useInnerText: true },
			);
			await expect(page.getByRole("button")).toHaveText([
				"見本を再開する",
				"練習を消去",
			]);
			expect(
				await page.evaluate(() => document.documentElement.scrollWidth),
			).toBe(320);
			await button(page, "見本を再開する").click();
			await expect(panel(page)).toBeFocused();
			await expect(button(page, "送信を試す")).toHaveCount(0);
		};
		await resume();
		await expect(page.locator("#counts")).toHaveText("送信操作 1回　照会 0回");
		await button(page, "受付状況を照会").click();
		await resume();
		await expect(page.locator("#counts")).toHaveText("送信操作 1回　照会 1回");
		await button(page, "もう一度照会").click();
		await resume();
		await expect(page.locator("#counts")).toHaveText("送信操作 1回　照会 2回");
		if (scenario === "accepted") {
			await expect(panel(page)).toHaveAccessibleDescription(/DEMO-001/);
			await expect(panel(page).getByRole("button")).toHaveCount(0);
		} else {
			await button(page, "明細に戻る").click();
			await expect(button(page, "内容を確認しました")).toBeVisible();
		}
	});
}

test("equal totals in different years require independent review and match the two-line sample", async ({
	page,
}) => {
	await page.setViewportSize({ width: 320, height: 740 });
	await page.evaluate(() => {
		document.documentElement.style.fontSize = "200%";
	});
	const year = page.getByRole("radio", { name: "2025年分" });
	const original = page.getByRole("radio", { name: "2024年分" });
	await button(page, "内容を確認しました").click();
	const stale = await button(page, "送信を試す").elementHandle();
	await original.press("ArrowDown");
	await expect(year).toBeFocused();
	await expect(year).toBeChecked();
	await expect(button(page, "送信を試す")).toHaveCount(0);
	const sample = samples.cases.find(
		(row: { caseId: string }) =>
			row.caseId === "SYNTH-CASE-prescription-and-dental",
	);
	expect(sample.calculationStatus).toBe("ready_for_export");
	expect(sample.lines).toHaveLength(2);
	const article = page.getByRole("article");
	await expect(article).toHaveAccessibleName(
		sample.taxYear + "年分 " + sample.titleJa,
	);
	await expect(article.getByText(/SYNTH-LINE-001/)).toBeHidden();
	const details = article.locator("#prescription");
	await expect(details).toBeVisible();
	for (const [index, line] of sample.lines.entries()) {
		await expect(details.locator("p").nth(index)).toContainText(line.lineId);
		await expect(details.locator("dl").nth(index).locator("dd")).toHaveText(
			[line.amountJpy, line.reimbursedJpy, line.eligibleAmountJpy].map(
				(n) => n.toLocaleString("ja-JP") + "円",
			),
		);
	}
	await expect(page.locator("#total")).toContainText(
		sample.eligibleAmountJpy.toLocaleString("ja-JP") + "円",
	);
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
		320,
	);
	await year.press("ArrowUp");
	await stale?.evaluate((el) => (el as HTMLButtonElement).click());
	await expect(original).toBeChecked();
	await expect(button(page, "送信を試す")).toHaveCount(0);
	await expect(page.locator("#counts")).toHaveText("送信操作 0回　照会 0回");
});
test("a pending receipt keeps its year through pause, lookup and a newly reviewed retry", async ({
	page,
}) => {
	await page.locator('input[value="missing"]').check();
	const year = page.getByRole("radio", { name: "2025年分" });
	const original = page.getByRole("radio", { name: "2024年分" });
	await year.check();
	await send(page);
	await expect(original).toBeDisabled();
	await page.evaluate(() => window.dispatchEvent(new Event("pagehide")));
	await button(page, "見本を再開する").click();
	await expect(year).toBeChecked();
	await expect(year).toBeDisabled();
	await expect(panel(page)).toHaveAccessibleDescription(/2025年分/);
	await button(page, "受付状況を照会").click();
	await button(page, "もう一度照会").click();
	await expect(year).toBeDisabled();
	await button(page, "明細に戻る").click();
	await original.check();
	await send(page);
	await expect(panel(page)).toHaveAccessibleDescription(/2024年分.*DEMO-001/);
	await page.locator("#history summary").click();
	await expect(page.getByRole("listitem")).toHaveText([
		/^2025年分/,
		/^2025年分/,
		/^2025年分/,
		/^2024年分/,
	]);
	await button(page, "見本をリセット").click();
	await expect(original).toBeChecked();
	await expect(year).toBeEnabled();
});
test("changing the practice desk invalidates the original confirmation even after switching back", async ({
	page,
}) => {
	await page.setViewportSize({ width: 320, height: 720 });
	await page.evaluate(() => {
		document.documentElement.style.fontSize = "200%";
	});
	const a = page.getByRole("radio", { name: "テスト用の受付窓口 A" });
	const b = page.getByRole("radio", { name: "テスト用の受付窓口 B" });
	await button(page, "内容を確認しました").click();
	const stale = await button(page, "送信を試す").elementHandle();
	await a.press("ArrowDown");
	await expect(b).toBeChecked();
	await expect(b).toBeFocused();
	await expect(panel(page)).toHaveAccessibleDescription(/受付窓口 B/);
	await expect(button(page, "送信を試す")).toHaveCount(0);
	await b.press("ArrowUp");
	await expect(a).toBeChecked();
	await stale?.evaluate((el) => (el as HTMLButtonElement).click());
	await expect(button(page, "送信を試す")).toHaveCount(0);
	await expect(page.locator("#counts")).toHaveText("送信操作 0回　照会 0回");
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
		320,
	);
});

for (const scenario of ["accepted", "missing"]) {
	test(
		"lookup stays bound to the reviewed desk after pause for " + scenario,
		async ({ page }) => {
			await page.locator('input[value="' + scenario + '"]').check();
			const a = page.getByRole("radio", { name: "テスト用の受付窓口 A" });
			const b = page.getByRole("radio", { name: "テスト用の受付窓口 B" });
			await b.check();
			await send(page);
			await expect(a).toBeDisabled();
			await expect(panel(page)).toHaveAccessibleDescription(/受付窓口 B/);
			await button(page, "受付状況を照会").click();
			await page.evaluate(() => window.dispatchEvent(new Event("pagehide")));
			await expect(b).toHaveCount(0);
			await button(page, "見本を再開する").click();
			await expect(b).toBeChecked();
			await expect(a).toBeDisabled();
			await button(page, "もう一度照会").click();
			await expect(panel(page)).toHaveAccessibleDescription(/受付窓口 B/);
			await expect(a).toBeDisabled();
			await expect(page.locator("#counts")).toHaveText(
				"送信操作 1回　照会 2回",
			);
			if (scenario === "missing") {
				await button(page, "明細に戻る").click();
				await a.check();
				await expect(button(page, "送信を試す")).toHaveCount(0);
				await send(page);
				await expect(panel(page)).toHaveAccessibleDescription(
					/受付窓口 A.*DEMO-001/,
				);
				await expect(page.locator("#counts")).toHaveText(
					"送信操作 2回　照会 2回",
				);
			} else
				await expect(panel(page)).toHaveAccessibleDescription(
					/受付窓口 B.*DEMO-001/,
				);
			await button(page, "見本をリセット").click();
			await expect(a).toBeChecked();
			await expect(b).toBeEnabled();
		},
	);
}

for (const scenario of ["accepted", "missing", "rejected"]) {
	test(
		"history only shows observed outcomes on the reviewed desk for " + scenario,
		async ({ page }) => {
			await page.setViewportSize({ width: 320, height: 780 });
			await page.evaluate(() => {
				document.documentElement.style.fontSize = "200%";
			});
			const summary = page.getByText("操作履歴（見本）", { exact: true });
			const events = page.getByRole("listitem");
			await expect(summary).toBeHidden();
			await page.locator('input[value="' + scenario + '"]').check();
			await page.getByRole("radio", { name: "テスト用の受付窓口 B" }).check();
			await send(page);
			await summary.press("Enter");
			const expected = [
				"2024年分 送信 1回目 窓口 B" +
					(scenario === "rejected"
						? "受け付けられませんでした"
						: "受付状況は不明です"),
			];
			await expect(events).toHaveText(expected);
			if (scenario !== "rejected") {
				await button(page, "受付状況を照会").click();
				expected.push("2024年分 照会 1回目 窓口 B照会できませんでした");
				await expect(events).toHaveText(expected);
				await page.evaluate(() => window.dispatchEvent(new Event("pagehide")));
				await expect(summary).toBeHidden();
				await button(page, "見本を再開する").click();
				await expect(events).toHaveCount(0);
				await summary.click();
				await expect(events).toHaveText(expected);
				await button(page, "もう一度照会").click();
				expected.push(
					"2024年分 照会 2回目 窓口 B" +
						(scenario === "accepted" ? "受付済みです" : "受付記録はありません"),
				);
			}
			if (scenario !== "accepted") {
				await button(page, "明細に戻る").click();
				await page.getByRole("radio", { name: "テスト用の受付窓口 A" }).check();
				await expect(events).toHaveText(expected);
				await send(page);
				expected.push("2024年分 送信 2回目 窓口 A受付済みです");
			}
			await expect(events).toHaveText(expected);
			await expect(page.locator("#history")).not.toContainText(
				/DEMO-|SYNTH-|円/,
			);
			expect(
				await page.evaluate(() => document.documentElement.scrollWidth),
			).toBe(320);
			await page
				.locator(
					'input[value="' +
						(scenario === "missing" ? "accepted" : "missing") +
						'"]',
				)
				.check();
			await expect(summary).toBeHidden();
			await expect(page.locator("#events li")).toHaveCount(0);
			await send(page);
			await button(page, "見本をリセット").click();
			await expect(page.locator("#events li")).toHaveCount(0);
		},
	);
}

for (const scenario of ["missing", "rejected"]) {
	test(`retry review compares the last resolved example for ${scenario}`, async ({
		page,
	}) => {
		await page.setViewportSize({ width: 320, height: 800 });
		await page.evaluate(() => {
			document.documentElement.style.fontSize = "200%";
		});
		const retry = page.locator("#retry");
		await page.locator(`input[value="${scenario}"]`).check();
		await send(page);
		await expect(retry).toBeHidden();
		if (scenario === "missing") {
			await button(page, "受付状況を照会").click();
			await expect(retry).toBeEmpty();
			await expect(button(page, "送信を試す")).toHaveCount(0);
			await button(page, "もう一度照会").click();
		}
		await button(page, "明細に戻る").click();
		await expect(retry).toContainText("対象年、明細、送信先は前回と同じです");
		await expect(retry).toContainText(
			scenario === "missing"
				? "受付記録はありません"
				: "受け付けられませんでした",
		);
		await page.getByRole("radio", { name: "テスト用の受付窓口 B" }).check();
		await expect(retry).toContainText("今回の変更点は送信先です");
		await button(page, "内容を確認しました").click();
		await page.getByRole("radio", { name: "2025年分" }).check();
		await expect(button(page, "送信を試す")).toHaveCount(0);
		await button(page, "内容を確認しました").click();
		await expect(panel(page)).toHaveAccessibleDescription(
			/2025年分.*窓口 B.*前回は2024年分、窓口 A.*対象年と明細、送信先/,
		);
		expect(
			await page.evaluate(() => document.documentElement.scrollWidth),
		).toBe(320);
		await page.evaluate(() => window.dispatchEvent(new Event("pagehide")));
		await expect(retry).toBeHidden();
		await button(page, "見本を再開する").click();
		await expect(button(page, "送信を試す")).toHaveCount(0);
		await expect(retry).toContainText("前回は2024年分、窓口 A");
		await page.getByRole("radio", { name: "テスト用の受付窓口 A" }).check();
		await expect(retry).toContainText("今回の変更点は対象年と明細です");
		await send(page);
		await expect(retry).toBeEmpty();
		await expect(page.locator("#counts")).toContainText("送信操作 2回");
		await expect(panel(page)).toHaveAccessibleDescription(
			/2025年分.*窓口 A.*DEMO-001/,
		);
	});
}

test("reset, a different scenario and reload forget the retry comparison", async ({
	page,
}) => {
	for (const action of ["reset", "change", "reload"]) {
		await page.getByRole("radio", { name: "受付先から断られる" }).check();
		await send(page);
		await button(page, "明細に戻る").click();
		await expect(page.locator("#retry")).toBeVisible();
		if (action === "reset") await button(page, "見本をリセット").click();
		if (action === "change")
			await page.getByRole("radio", { name: "受付前に通信が切れる" }).check();
		if (action === "reload") await page.reload();
		await expect(page.locator("#retry")).toBeEmpty();
		await expect(page.locator("#events li")).toHaveCount(0);
		await expect(panel(page)).not.toHaveAccessibleDescription(/前回/);
	}
});

for (const scenario of [
	"wrong-year",
	"wrong-desk",
	"wrong-version",
	"wrong-request",
	"wrong-rules",
]) {
	test(`a mismatched receipt stays unresolved through pause and a fresh lookup for ${scenario}`, async ({
		page,
	}) => {
		await page.setViewportSize({ width: 320, height: 780 });
		await page.locator(`input[value="${scenario}"]`).check();
		await page.locator('input[value="2025"]').check();
		await page.locator('input[value="corrected"]').check();
		await page.locator('input[value="B"]').check();
		await send(page);
		await button(page, "受付状況を照会").press("Enter");
		await expect(panel(page)).toHaveAccessibleName("照会できませんでした");
		await button(page, "もう一度照会").press("Enter");
		await expect(panel(page)).toBeFocused();
		await expect(panel(page)).toHaveAccessibleName("受付記録が一致しません");
		await expect(panel(page)).toHaveAccessibleDescription(
			/2025年分.*窓口 B.*訂正後の明細.*再送せず/,
		);
		await expect(panel(page).getByRole("button")).toHaveCount(1);
		await expect(page.locator("#history")).not.toContainText(
			/DEMO-|2024年分|窓口 A|受付済みです|受付記録はありません/,
		);
		await expect(page.locator("#events li")).toHaveCount(3);
		await expect(page.locator("#exercise")).not.toContainText(
			/DEMO-|synthetic-expenses-v2/,
		);
		await expect(page.locator("#retry")).toBeHidden();
		await page.evaluate(() => window.dispatchEvent(new Event("pagehide")));
		await expect(panel(page)).toHaveCount(0);
		await button(page, "見本を再開する").click();
		await expect(panel(page)).toHaveAccessibleName("受付記録が一致しません");
		for (const radio of await page
			.locator("#year input, #version input, #destination input")
			.all()) {
			await expect(radio).toBeDisabled();
		}
		await expect(page.locator('input[value="2025"]')).toBeChecked();
		await expect(page.locator('input[value="B"]')).toBeChecked();
		await expect(page.locator("#counts")).toHaveText("送信操作 1回　照会 2回");
		await expect(button(page, "送信を試す")).toHaveCount(0);
		await expect(button(page, "明細に戻る")).toHaveCount(0);
		await button(page, "もう一度照会").click();
		await expect(panel(page)).toHaveAccessibleName("受付済みです");
		await expect(panel(page)).toHaveAccessibleDescription(
			/2025年分.*窓口 B.*訂正後の明細.*DEMO-001/,
		);
		await expect(page.locator("#counts")).toHaveText("送信操作 1回　照会 3回");
		await expect(page.locator("#events li")).toHaveCount(4);
		expect(
			await page.evaluate(() => document.documentElement.scrollWidth),
		).toBe(320);
	});
}

test("revising equal totals invalidates confirmation and shows what changed before retry", async ({
	page,
}) => {
	await page.setViewportSize({ width: 320, height: 780 });
	await page.locator('input[value="rejected"]').check();
	await send(page);
	await button(page, "明細に戻る").click();
	const corrected = page.getByRole("radio", { name: "訂正後の明細" });
	const original = page.getByRole("radio", { name: "元の明細" });
	await button(page, "内容を確認しました").click();
	const oldSend = await button(page, "送信を試す").elementHandle();
	await corrected.check();
	await oldSend?.evaluate((el) => el.dispatchEvent(new Event("click")));
	await expect(button(page, "送信を試す")).toHaveCount(0);
	await expect(page.locator("#consultation dd")).toHaveText([
		"16,000円",
		"4,000円",
	]);
	await expect(page.locator("#total dd")).toHaveText("12,000円");
	await expect(panel(page)).toHaveAccessibleDescription(
		/訂正後の明細.*前回は.*元の明細.*変更点は明細の版です/,
	);
	await button(page, "内容を確認しました").click();
	await original.check();
	await expect(button(page, "送信を試す")).toHaveCount(0);
	await expect(page.locator("#consultation dd")).toHaveText([
		"15,000円",
		"3,000円",
	]);
	await expect(page.locator("#counts")).toHaveText("送信操作 1回　照会 0回");
	await corrected.check();
	await send(page);
	await expect(page.locator("#events li").last()).toContainText(
		"訂正後の明細受付済みです",
	);
	await expect(page.locator("#counts")).toHaveText("送信操作 2回　照会 0回");
	await button(page, "見本をリセット").click();
	await expect(original).toBeChecked();
	await expect(page.locator("#correction")).toBeHidden();
	await expect(page.locator("#consultation dd")).toHaveText([
		"15,000円",
		"3,000円",
	]);
});

test("same desk and year cannot resolve a corrected bill using its original receipt", async ({
	page,
}) => {
	await page.setViewportSize({ width: 320, height: 780 });
	await page.locator('input[value="wrong-version"]').check();
	await page.locator('input[value="2025"]').check();
	await page.locator('input[value="corrected"]').check();
	await expect(page.locator("#prescription dd")).toHaveText([
		"5,500円",
		"1,500円",
		"4,000円",
		"9,000円",
		"1,000円",
		"8,000円",
	]);
	await send(page);
	await button(page, "受付状況を照会").click();
	await button(page, "もう一度照会").click();
	await expect(panel(page)).toHaveAccessibleName("受付記録が一致しません");
	await expect(page.locator("#events")).not.toContainText(/元の明細|DEMO-/);
	await page.evaluate(() => window.dispatchEvent(new Event("pagehide")));
	await button(page, "見本を再開する").click();
	await expect(page.locator('input[value="original"]')).toBeDisabled();
	await expect(page.locator('input[value="corrected"]')).toBeChecked();
	await expect(panel(page)).toHaveAccessibleDescription(
		/2025年分.*訂正後の明細.*再送せず/,
	);
	await expect(panel(page).getByRole("button")).toHaveCount(1);
	await button(page, "もう一度照会").click();
	await expect(panel(page)).toHaveAccessibleDescription(
		/訂正後の明細.*DEMO-001/,
	);
	await expect(page.locator("#counts")).toHaveText("送信操作 1回　照会 3回");
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
		320,
	);
});

for (const scenario of ["accepted", "missing", "wrong-desk"]) {
	test(`repeated lookup outages preserve the next reply for ${scenario}`, async ({
		page,
	}) => {
		await page.locator(`input[value="${scenario}"]`).check();
		const outage = page.getByRole("checkbox", {
			name: "次の照会で通信エラーを試す（見本）",
		});
		await send(page);
		await expect(outage).toHaveCount(0);
		await button(page, "受付状況を照会").press("Enter");
		for (let count = 2; count <= 3; count++) {
			await expect(outage).not.toBeChecked();
			await outage.press("Space");
			await expect(outage).toBeChecked();
			if (count === 2) {
				await page.keyboard.press("Escape");
				await button(page, "見本を再開する").press("Enter");
				await expect(outage).not.toBeChecked();
				await expect(page.locator("#events li")).toHaveCount(2);
				await outage.check();
			}
			await button(page, "もう一度照会").press("Enter");
			await expect(panel(page)).toBeFocused();
			await expect(panel(page)).toHaveAccessibleName("照会できませんでした");
			await expect(panel(page).getByRole("button")).toHaveCount(1);
			await expect(page.locator("#counts")).toHaveText(
				`送信操作 1回　照会 ${count}回`,
			);
			await expect(page.locator("#events li").last()).toContainText(
				"照会できませんでした",
			);
		}
		await button(page, "もう一度照会").press("Enter");
		if (scenario === "wrong-desk") {
			await expect(panel(page)).toHaveAccessibleName("受付記録が一致しません");
			await outage.check();
			await button(page, "もう一度照会").click();
			await expect(panel(page)).toHaveAccessibleName("照会できませんでした");
			await button(page, "もう一度照会").click();
		}
		await expect(panel(page)).toHaveAccessibleName(
			scenario === "missing" ? "受付記録はありません" : "受付済みです",
		);
		await expect(outage).toHaveCount(0);
		await expect(page.locator("#counts")).toHaveText(
			`送信操作 1回　照会 ${scenario === "wrong-desk" ? 6 : 4}回`,
		);
		await button(page, "見本をリセット").click();
		await expect(page.locator("#events li")).toHaveCount(0);
	});
}
