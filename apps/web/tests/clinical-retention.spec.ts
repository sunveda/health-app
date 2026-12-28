import { expect, test } from "@playwright/test";

const prototype = new URL(
	"../../../docs/prototypes/clinical-retention.html",
	import.meta.url,
).href;

for (const stage of ["quarantined", "open"] as const) {
	test(`restoring an older snapshot preserves expiry from the ${stage} stage`, async ({
		context,
		page,
	}) => {
		await context.setOffline(true);
		await page.setViewportSize({ width: 320, height: 640 });
		await page.goto(prototype);
		const openA = page.getByRole("button", {
			name: "文書 A を開く",
			exact: true,
		});
		const openB = page.getByRole("button", { name: "文書 B を開く" });
		const scan = page.getByRole("button", {
			name: "文書 A の検査成功を通知する",
		});
		const restore = page.getByRole("button", {
			name: "期限前のバックアップを復元する",
		});
		const expire = page.getByRole("button", {
			name: "文書 A の保存期限を過ぎる",
		});
		const contentA = page.getByText("文書 A の見本内容", { exact: true });
		const contentB = page.getByText("文書 B の見本内容", { exact: true });

		await expect(openA).toBeDisabled();
		if (stage === "open") {
			await scan.click();
			await openA.click();
			await expect(contentA).toBeVisible();
			// The same snapshot actually rewinds the active record before expiry.
			await restore.click();
			await expect(openA).toBeDisabled();
			await expect(contentA).toHaveCount(0);
			await scan.click();
			await openA.click();
		}
		await expire.click();
		await expect(restore).toBeFocused();
		await expect(contentA).toHaveCount(0);

		for (const status of ["削除処理中", "削除の再試行待ち", "削除済み"]) {
			await restore.click();
			await scan.click();
			await expect(page.getByRole("status")).toHaveText(
				"検査通知による変更はありません。",
			);
			await expect(page.getByText(status, { exact: true })).toBeVisible();
			await expect(openA).toBeDisabled();
			await expect(expire).toBeDisabled();
			await openB.click();
			await expect(contentB).toBeVisible();
			await expect(contentA).toHaveCount(0);
			if (status === "削除処理中") {
				await page.getByRole("button", { name: "削除の中断を試す" }).click();
				await expect(
					page.getByRole("button", { name: "削除を再試行する" }),
				).toBeFocused();
			} else if (status === "削除の再試行待ち") {
				const retry = page.getByRole("button", { name: "削除を再試行する" });
				await retry.click();
			}
		}
	});
}

for (const reason of ["文書 A の保存期限を過ぎる", "文書 A を削除する"]) {
	test(`old read permission stays revoked after ${reason}`, async ({
		context,
		page,
	}) => {
		await context.setOffline(true);
		await page.setViewportSize({ width: 320, height: 720 });
		const traffic: string[] = [];
		page.on("request", (request) => {
			if (/^https?:/.test(request.url())) traffic.push(request.url());
		});
		await page.goto(prototype);
		await page.addStyleTag({ content: "html {font-size:200% !important}" });
		const control = (name: string) =>
			page.getByRole("button", { name, exact: true });
		const replay = control("前の閲覧許可で文書 A を開く");
		const restore = control("期限前のバックアップを復元する");
		const scan = control("文書 A の検査成功を通知する");
		const open = control("文書 A を開く");
		const other = control("文書 B を開く");
		const viewer = page.locator("#contents");
		const denied = async () => {
			await replay.click();
			await expect(page.getByRole("status")).toHaveText(
				"以前の閲覧許可は使えません。",
			);
			await expect(viewer).toHaveText("文書 B の見本内容");
		};
		await expect(replay).toBeDisabled();
		await scan.click();
		await open.click();
		await other.click();
		await replay.click();
		await expect(viewer).toHaveText("文書 A の見本内容");
		// Restoring and re-scanning may make A available again, but never restores an old permission.
		await restore.click();
		await scan.click();
		await other.click();
		await denied();
		await open.click();
		await expect(viewer).toHaveText("文書 A の見本内容");
		await control(reason).click();
		if (reason === "文書 A を削除する")
			await page.locator("#confirm-delete").click();
		await expect(restore).toBeFocused();
		await expect(viewer).toHaveText("");
		await expect(control("文書 A を削除する")).toBeDisabled();
		await expect(control("文書 A の保存期限を過ぎる")).toBeDisabled();
		await other.click();
		for (const action of ["削除の中断を試す", "削除を再試行する", null]) {
			await denied();
			await restore.click();
			await scan.click();
			await denied();
			await expect(open).toBeDisabled();
			if (action) await control(action).click();
		}
		expect(
			await page.evaluate(
				() => document.documentElement.scrollWidth <= innerWidth,
			),
		).toBe(true);
		await page.reload();
		await expect(replay).toBeDisabled();
		await expect(viewer).toHaveText("");
		expect(traffic).toEqual([]);
	});
}

for (const reason of ["文書 A の保存期限を過ぎる", "文書 A を削除する"]) {
	test(`held scan requires the inspected version across restore and ${reason}`, async ({
		context,
		page,
	}) => {
		await context.setOffline(true);
		const traffic: string[] = [];
		page.on("request", (request) => {
			if (/^https?:/.test(request.url())) traffic.push(request.url());
		});
		await page.setViewportSize({ width: 320, height: 640 });
		await page.goto(prototype);
		await page.addStyleTag({ content: "html {font-size:200% !important}" });
		const button = (name: string) =>
			page.getByRole("button", { name, exact: true });
		const hold = button("文書 A の検査結果を保留する");
		const deliver = button("保留した検査結果を届ける");
		const openA = button("文書 A を開く");
		const restore = button("期限前のバックアップを復元する");
		const viewer = page.locator("#contents");
		const stale = async (stage: string) => {
			await deliver.click();
			await expect(page.getByRole("status")).toHaveText(
				"以前の文書に対する検査結果は使えません。",
			);
			await expect(viewer).toHaveText("文書 B の見本内容");
			await expect(page.locator("#state-a")).toHaveText(stage);
			await expect(openA).toBeDisabled();
		};
		await expect(deliver).toBeDisabled();
		await hold.click();
		await expect(openA).toBeDisabled();
		await button("文書 B を開く").click();
		await deliver.click();
		await expect(openA).toBeEnabled();
		await expect(hold).toBeDisabled();
		await deliver.click();
		await expect(page.getByRole("status")).toHaveText(
			"検査通知による変更はありません。",
		);
		await expect(viewer).toHaveText("文書 B の見本内容");
		await restore.click();
		await stale("隔離中");
		await hold.click();
		await deliver.click();
		await expect(openA).toBeEnabled();
		await restore.click();
		await hold.click();
		await button(reason).click();
		if (reason === "文書 A を削除する")
			await page.locator("#confirm-delete").click();
		await stale("削除処理中");
		await button("削除の中断を試す").click();
		await restore.click();
		await stale("削除の再試行待ち");
		await button("削除を再試行する").click();
		await restore.click();
		await stale("削除済み");
		expect(
			await page.evaluate(
				() => document.documentElement.scrollWidth <= innerWidth,
			),
		).toBe(true);
		await page.reload();
		await expect(deliver).toBeDisabled();
		expect(traffic).toEqual([]);
	});
}

for (const end of ["delete", "expire"]) {
	test(`lost review reply is retryable only for its original revision before ${end}`, async ({
		context,
		page,
	}) => {
		await context.setOffline(true);
		const traffic: string[] = [];
		page.on("request", (request) => {
			if (/^https?:/.test(request.url())) traffic.push(request.url());
		});
		await page.setViewportSize({ width: 320, height: 640 });
		await page.goto(prototype);
		await page.addStyleTag({ content: "html {font-size:200% !important}" });
		const click = (id: string) => page.locator("#" + id).click();
		const retry = page.getByRole("button", { name: "前の確認を再試行する" });
		const confirm = page.getByRole("button", {
			name: "文書 A の内容を確認した",
		});
		const count = page.locator("#review-count");
		const status = page.getByRole("status");
		const stale = async () => {
			await retry.click();
			await expect(status).toHaveText("以前の確認はこの文書には使えません。");
			await expect(count).toHaveText("0");
		};
		await expect(retry).toBeDisabled();
		await click("scan");
		await expect(confirm).toBeDisabled();
		await click("open-a");
		await expect(count).toHaveText("0");
		await page
			.getByRole("button", { name: "確認の応答が届かない状態を試す" })
			.click();
		await expect(status).toContainText("応答が届きません");
		await expect(retry).toBeFocused();
		await expect(count).toHaveText("1");
		await expect(confirm).toBeDisabled();
		await click("open-b");
		for (let n = 0; n < 2; n++) {
			await retry.click();
			await expect(status).toHaveText("文書 A の確認を記録しました。");
			await expect(count).toHaveText("1");
			await expect(page.locator("#contents")).toContainText("文書 B");
		}
		await click("restore");
		await stale();
		await click("scan");
		await click("open-a");
		await stale();
		await confirm.click();
		await expect(count).toHaveText("1");
		await click(end);
		if (end === "delete") await click("confirm-delete");
		await stale();
		await expect(page.locator("#contents")).toBeHidden();
		await click("interrupt");
		await click("restore");
		await stale();
		await click("finish");
		await click("open-b");
		await stale();
		await expect(page.locator("#contents")).toContainText("文書 B");
		await expect(page.locator("#open-a")).toBeDisabled();
		await expect(confirm).toBeDisabled();
		expect(
			await page.evaluate(() => document.documentElement.scrollWidth),
		).toBe(320);
		expect(traffic).toEqual([]);
	});
}

for (const outcome of ["拒否", "エラー"]) {
	test(`scan ${outcome} survives cleanup retries, late success and snapshot restore`, async ({
		context,
		page,
	}) => {
		await context.setOffline(true);
		await page.setViewportSize({ width: 320, height: 720 });
		const traffic: string[] = [];
		page.on("request", (request) => {
			if (/^https?:/.test(request.url())) traffic.push(request.url());
		});
		await page.goto(prototype);
		await page.addStyleTag({ content: "html {font-size:200% !important}" });
		const control = (name: string) =>
			page.getByRole("button", { name, exact: true });
		const hold = control("文書 A の検査結果を保留する");
		const fail = control(`文書 A の検査で${outcome}を試す`);
		const restore = control("期限前のバックアップを復元する");
		const checkBlocked = async (state: string) => {
			await expect(page.locator("#rejection")).toBeVisible();
			await expect(page.locator("#rejection")).toHaveText(
				"文書 A を受け付けられませんでした。",
			);
			await expect(page.locator("#state-a")).toHaveText("受付不可");
			await expect(page.locator("#cleanup")).toHaveText(
				`受信データ（検証用） · ${state}`,
			);
			await expect(control("文書 A を開く")).toBeDisabled();
			await expect(control("文書 A の内容を確認した")).toBeDisabled();
			await expect(page.locator("#contents")).toHaveText("文書 B の見本内容");
			await expect(fail).toBeDisabled();
		};

		await hold.click();
		await control("文書 B を開く").click();
		await fail.click();
		await expect(restore).toBeFocused();
		await checkBlocked("削除処理中");
		await control("削除の中断を試す").click();
		for (const stage of ["削除の再試行待ち", "削除済み"]) {
			await restore.click();
			await control("保留した検査結果を届ける").click();
			await control("文書 A の検査成功を通知する").click();
			await checkBlocked(stage);
			if (stage === "削除の再試行待ち") {
				await control("削除を再試行する").click();
			}
		}
		await expect(control("削除処理を完了する")).toBeDisabled();
		expect(
			await page.evaluate(() => document.documentElement.scrollWidth),
		).toBeLessThanOrEqual(320);
		await page.reload();
		await expect(page.locator("#rejection")).toBeHidden();
		await control("文書 A の検査成功を通知する").click();
		await expect(fail).toBeDisabled();
		await expect(control("文書 A を開く")).toBeEnabled();
		expect(traffic).toEqual([]);
	});
}

for (const start of ["unopened", "reviewed", "deleting"] as const) {
	test(`changing users clears the owner panel and invalidates old grants from ${start}`, async ({
		context,
		page,
	}) => {
		await context.setOffline(true);
		await page.setViewportSize({ width: 320, height: 720 });
		const traffic: string[] = [];
		page.on("request", (r) => {
			if (/^https?:/.test(r.url())) traffic.push(r.url());
		});
		await page.goto(prototype);
		await page.addStyleTag({ content: "html {font-size:200% !important}" });
		const actor = page.getByRole("combobox", { name: "見本の利用者" });
		const control = (name: string) =>
			page.getByRole("button", { name, exact: true });
		const open = control("文書 A を開く");
		const status = page.getByRole("status");
		if (start === "unopened") {
			await control("文書 A の検査結果を保留する").click();
		} else {
			await control("文書 A の検査成功を通知する").click();
			await open.click();
			await control("確認の応答が届かない状態を試す").click();
			await expect(page.locator("#contents")).toBeVisible();
			if (start === "deleting") {
				await control("文書 A を削除する").click();
				await page.locator("#confirm-delete").click();
				await control("削除の中断を試す").click();
			}
		}
		const staleDelete = await control("文書 A を削除する").elementHandle();
		for (const who of ["out", "other"]) {
			await actor.selectOption(who);
			await expect(page.locator("#owner-view")).toHaveCount(0);
			await expect(page.locator("body")).not.toContainText(
				/文書 [AB]|見本内容|削除の再試行待ち|確認記録/,
			);
			await expect(status).toBeEmpty();
			await staleDelete.evaluate((el) => (el as HTMLButtonElement).click());
			await control("前の閲覧許可を試す").click();
			await expect(status).toHaveText("以前の閲覧許可は使えません。");
			await expect(page.getByRole("button")).toHaveCount(1);
		}
		await actor.selectOption("owner");
		await expect(page.locator("#contents")).toBeEmpty();
		await expect(page.locator("#contents")).toBeHidden();
		await expect(control("文書 A の内容を確認した")).toBeDisabled();
		const old = control("前の閲覧許可で文書 A を開く");
		if (start === "unopened") {
			await expect(old).toBeDisabled();
			await control("保留した検査結果を届ける").click();
		} else {
			await old.click();
			await expect(status).toHaveText("以前の閲覧許可は使えません。");
			await control("前の確認を再試行する").click();
			await expect(status).toHaveText("以前の確認はこの文書には使えません。");
			await expect(page.locator("#contents")).toBeEmpty();
		}
		await expect(page.locator("#review-count")).toHaveText(
			start === "reviewed" ? "1" : "0",
		);
		if (start === "deleting") {
			await expect(open).toBeDisabled();
			await expect(control("削除を再試行する")).toBeEnabled();
		} else {
			await open.click();
			await expect(page.locator("#contents")).toHaveText("文書 A の見本内容");
			await actor.selectOption("other");
			await expect(page.locator("#contents")).toHaveCount(0);
			await actor.selectOption("owner");
			await old.click();
			await expect(status).toHaveText("以前の閲覧許可は使えません。");
		}
		expect(
			await page.evaluate(() => document.documentElement.scrollWidth),
		).toBeLessThanOrEqual(320);
		expect(traffic).toEqual([]);
	});
}

for (const exit of ["manual", "hidden", "cache"] as const) {
	test(`leaving through ${exit} retires document and review permissions without undoing work`, async ({
		context,
		page,
	}) => {
		await context.setOffline(true);
		await page.setViewportSize({ width: 320, height: 680 });
		const requests: string[] = [];
		page.on("request", (r) => {
			if (/^https?:/.test(r.url())) requests.push(r.url());
		});
		await page.goto(prototype);
		const actor = page.locator("#actor");
		const leave = async () => {
			if (exit === "manual") {
				await page.locator("#leave").click();
				await expect(actor).toBeFocused();
			} else if (exit === "hidden") {
				await page.evaluate(() => {
					Object.defineProperty(document, "hidden", {
						configurable: true,
						value: true,
					});
					document.dispatchEvent(new Event("visibilitychange"));
				});
				await actor.selectOption("owner");
				await expect(page.locator("#owner-view")).toHaveCount(0);
				await page.evaluate(() => {
					Reflect.deleteProperty(document, "hidden");
					document.dispatchEvent(new Event("visibilitychange"));
				});
			} else {
				await page.evaluate(() => {
					window.dispatchEvent(
						new PageTransitionEvent("pagehide", { persisted: true }),
					);
					window.dispatchEvent(
						new PageTransitionEvent("pageshow", { persisted: true }),
					);
				});
			}
			await expect(actor).toHaveValue("out");
			await expect(page.locator("#owner-view")).toHaveCount(0);
			await expect(page.locator("body")).not.toContainText(
				/文書 [AB]|見本内容|削除の再試行待ち|確認記録/,
			);
			await expect(page.locator("#leave")).toHaveCount(0);
		};
		await page.locator("#scan").click();
		await page.locator("#open-a").click();
		await page.locator("#lose-reply").click();
		const stale = await page.locator("#delete").elementHandle();
		await leave();
		await stale.evaluate((el) => (el as HTMLButtonElement).click());
		await actor.selectOption("owner");
		await expect(page.locator("#contents")).toBeEmpty();
		await expect(page.locator("#review-count")).toHaveText("1");
		await page.locator("#replay").click();
		await expect(page.locator("#result")).toContainText(
			"以前の閲覧許可は使えません",
		);
		await page.locator("#retry-review").click();
		await expect(page.locator("#result")).toContainText(
			"以前の確認はこの文書には使えません",
		);
		await page.locator("#open-a").click();
		await expect(page.locator("#contents")).toBeVisible();
		await page.locator("#delete").click();
		await page.locator("#confirm-delete").click();
		await page.locator("#interrupt").click();
		await leave();
		await actor.selectOption("owner");
		await expect(page.locator("#state-a")).toHaveText("削除の再試行待ち");
		await expect(page.locator("#open-a")).toBeDisabled();
		await page.locator("#finish").click();
		await expect(page.locator("#state-a")).toHaveText("削除済み");
		expect(requests).toEqual([]);
	});
}

test("deletion requires a fresh choice and cancellation preserves access and review", async ({
	context,
	page,
}) => {
	await context.setOffline(true);
	await page.setViewportSize({ width: 320, height: 640 });
	await page.goto(prototype);
	await page.evaluate(() => {
		document.documentElement.style.fontSize = "200%";
	});
	const open = page.locator("#delete");
	const dialog = page.getByRole("dialog", { name: "文書 A を削除しますか？" });
	const keep = dialog.getByRole("button", { name: "キャンセル" });
	const confirm = dialog.getByRole("button", {
		name: "文書 A の削除を確定する",
	});
	await open.click();
	await expect(keep).toBeFocused();
	await keep.click();
	await expect(open).toBeFocused();
	await expect(page.locator("#state-a")).toHaveText("隔離中");
	await page.locator("#scan").click();
	await page.locator("#open-a").click();
	await page.locator("#confirm").click();
	await open.click();
	await expect(keep).toBeFocused();
	await expect(dialog).toHaveAccessibleDescription(
		/バックアップからも復元できません/,
	);
	expect(await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(
		true,
	);
	await page.keyboard.press("Escape");
	await expect(open).toBeFocused();
	await expect(page.locator("#contents")).toContainText("文書 A");
	await expect(page.locator("#review-count")).toHaveText("1");
	await page.locator("#replay").click();
	await expect(page.locator("#contents")).toContainText("文書 A");
	await open.click();
	await confirm.click();
	await expect(dialog).toHaveCount(0);
	await expect(page.locator("#state-a")).toHaveText("削除処理中");
	await expect(page.locator("#restore")).toBeFocused();
	await expect(page.locator("#contents")).toBeEmpty();
	await expect(page.locator("#open-b")).toBeEnabled();
});

for (const transition of ["pagehide", "restore", "expire"]) {
	test(
		"a pending removal is dismissed on " + transition,
		async ({ context, page }) => {
			await context.setOffline(true);
			await page.goto(prototype);
			await page.locator("#delete").click();
			const stale = await page.locator("#confirm-delete").elementHandle();
			await page.evaluate((action) => {
				if (action === "pagehide")
					window.dispatchEvent(new PageTransitionEvent("pagehide"));
				else document.getElementById(action)?.click();
			}, transition);
			await expect(page.getByRole("dialog")).toHaveCount(0);
			if (transition === "pagehide")
				await page.locator("#actor").selectOption("owner");
			await stale.evaluate((el) => (el as HTMLButtonElement).click());
			await expect(page.locator("#state-a")).toHaveText(
				transition === "expire" ? "削除処理中" : "隔離中",
			);
			await expect(page.locator("#open-b")).toBeEnabled();
		},
	);
}

for (const event of ["delete", "expire"]) {
	test(
		"redelivering " + event + " during scanning never restarts cleanup",
		async ({ context, page }) => {
			await context.setOffline(true);
			await page.setViewportSize({ width: 320, height: 680 });
			await page.goto(prototype);
			await page.addStyleTag({ content: "html {font-size:200% !important}" });
			const click = (id: string) => page.locator("#" + id).click();
			const repeat = page.locator("#repeat-removal");
			const progress = page.locator("#removal-progress");
			await expect(repeat).toBeHidden();
			await click("hold-scan");
			await click("open-b");
			await click(event);
			if (event === "delete") {
				const lost = page.locator("#lose-removal");
				await lost.check();
				await click("keep");
				await expect(repeat).toBeHidden();
				await click("delete");
				await expect(lost).not.toBeChecked();
				await lost.check();
				await click("confirm-delete");
				await expect(page.locator("#check-removal")).toBeFocused();
				await expect(progress).toContainText("応答が届きませんでした");
			}
			await click("deliver-scan");
			for (const [action, stage] of [
				["", "削除処理中"],
				["interrupt", "削除の再試行待ち"],
				["finish", "削除済み"],
			] as const) {
				if (action) await click(action);
				await expect(progress).toContainText(stage);
				await repeat.click();
				await expect(progress).not.toContainText("応答が届きませんでした");
				await expect(progress).toContainText(stage);
				await expect(progress).toContainText("· 1 件");
				await expect(page.locator("#state-a")).toHaveText(stage);
				await expect(page.locator("#open-a")).toBeDisabled();
				await expect(page.locator("#contents")).toHaveText("文書 B の見本内容");
			}
			expect(
				await page.evaluate(() => document.documentElement.scrollWidth),
			).toBe(320);
			if (event === "delete") {
				await click("leave");
				await page.locator("#actor").selectOption("owner");
			} else await click("restore");
			await expect(repeat).toBeHidden();
			await expect(progress).toBeEmpty();
			await expect(page.locator("#state-a")).toHaveText("削除済み");
		},
	);
}

test("read-only review status resolves a lost reply without opening A or submitting again", async ({
	context,
	page,
}) => {
	await context.setOffline(true);
	await page.goto(prototype);
	await page.setViewportSize({ width: 320, height: 640 });
	await page.addStyleTag({ content: "html {font-size:200% !important}" });
	const lookup = page.getByRole("button", {
		name: "文書 A の確認状況を照会する",
	});
	const state = page.locator("#review-status");
	const count = page.locator("#review-count");
	const click = (id: string) => page.locator("#" + id).click();
	await expect(lookup).toBeHidden();
	await click("scan");
	await lookup.click();
	await expect(state).toHaveText("未確認");
	await expect(count).toHaveText("0");
	await expect(page.locator("#contents")).toBeHidden();
	await expect(page.locator("#replay")).toBeDisabled();
	await click("open-a");
	await click("lose-reply");
	await click("open-b");
	await expect(state).toHaveText("応答未確認");
	for (let i = 0; i < 2; i++) {
		await lookup.click();
		await expect(state).toHaveText("確認済み");
		await expect(count).toHaveText("1");
		await expect(page.locator("#contents")).toContainText("文書 B");
	}
	await click("leave");
	await expect(state).toHaveCount(0);
	await page.locator("#actor").selectOption("owner");
	await expect(state).toHaveText("確認済み");
	await expect(page.locator("#contents")).toBeHidden();
	await click("restore");
	await expect(lookup).toBeHidden();
	await expect(state).toBeEmpty();
	await click("scan");
	await lookup.click();
	await expect(state).toHaveText("未確認");
	await expect(count).toHaveText("0");
	await click("expire");
	await expect(state).toBeEmpty();
	await expect(lookup).toBeHidden();
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
		320,
	);
});

for (const source of ["delete", "expire", "reject-scan", "scan-error"]) {
	test(
		"a restored copy stays inaccessible through a storage outage after " +
			source,
		async ({ page, context }) => {
			await context.setOffline(true);
			await page.goto(prototype);
			await page.setViewportSize({ width: 320, height: 680 });
			await page.addStyleTag({ content: "html {font-size:200% !important}" });
			const button = page.getByRole("button", {
				name: "復元したコピーの削除失敗を試す",
			});
			const notice = page.locator("#restored-copy");
			const click = (id: string) => page.locator("#" + id).click();
			const rejected = source === "reject-scan" || source === "scan-error";
			const state = page.locator("#state-a");
			await expect(button).toBeHidden();
			await click("hold-scan");
			if (!rejected) {
				await click("scan");
				await click("open-a");
			}
			await click("open-b");
			await click(source);
			if (source === "delete") await click("confirm-delete");
			await expect(button).toBeHidden();
			await click("finish");
			await button.click();
			await expect(page.locator("#finish")).toBeFocused();
			await expect(button).toBeHidden();
			await expect(page.locator("#repeat-removal")).toBeHidden();
			await expect(notice).toBeVisible();
			await expect(state).toHaveText(
				rejected ? "受付不可" : "削除の再試行待ち",
			);
			await click("deliver-scan");
			if (!rejected) await click("replay");
			await expect(page.locator("#contents")).toContainText("文書 B");
			await click("restore");
			await click("leave");
			await expect(notice).toHaveCount(0);
			await page.locator("#actor").selectOption("owner");
			await expect(page.locator("#contents")).toBeHidden();
			await expect(notice).toBeVisible();
			await expect(page.locator("#open-a")).toBeDisabled();
			await expect(page.locator("#finish")).toHaveText("削除を再試行する");
			await click("finish");
			await expect(page.locator("#result")).toContainText(
				"コピーを削除しました",
			);
			await expect(notice).toBeHidden();
			await expect(state).toHaveText(rejected ? "受付不可" : "削除済み");
			await expect(button).toBeVisible();
			await expect(page.locator("#open-a")).toBeDisabled();
			await expect(page.locator("#open-b")).toBeEnabled();
			expect(
				await page.evaluate(() => document.documentElement.scrollWidth),
			).toBe(320);
		},
	);
}

for (const end of ["restore", "leave", "other"] as const) {
	test(
		"removal lookup neither sends nor retries cleanup and expires on " + end,
		async ({ context, page }) => {
			await context.setOffline(true);
			await page.setViewportSize({ width: 320, height: 680 });
			await page.goto(prototype);
			await page.addStyleTag({ content: "html {font-size:200% !important}" });
			const click = (id: string) => page.locator("#" + id).click();
			const check = page.getByRole("button", {
				name: "文書 A の削除状況を照会する",
			});
			const progress = page.locator("#removal-progress");
			await expect(check).toBeHidden();
			await click("open-b");
			await click("delete");
			await page.locator("#lose-removal").check();
			await click("confirm-delete");
			await expect(check).toBeFocused();
			await expect(progress).toContainText("応答が届きませんでした");
			for (const [action, stage] of [
				["", "削除処理中"],
				["", "削除処理中"],
				["interrupt", "削除の再試行待ち"],
				["finish", "削除済み"],
			] as const) {
				if (action) await click(action);
				await check.press("Enter");
				await expect(progress).not.toContainText("応答が届きませんでした");
				await expect(progress).toContainText(stage);
				await expect(progress).toContainText("· 1 件");
				await expect(progress).toContainText("· 1 回");
				await expect(page.locator("#result")).toContainText(
					"要求は再送していません",
				);
				await expect(page.locator("#open-a")).toBeDisabled();
				await expect(page.locator("#contents")).toHaveText("文書 B の見本内容");
			}
			await click("repeat-removal");
			await check.click();
			await expect(progress).toContainText("· 2 回");
			await expect(progress).toContainText("· 1 件");
			expect(
				await page.evaluate(() => document.documentElement.scrollWidth),
			).toBe(320);
			if (end === "other") await page.locator("#actor").selectOption("other");
			else await click(end);
			await expect(check).toBeHidden();
			if (end !== "restore") await page.locator("#actor").selectOption("owner");
			await expect(check).toBeHidden();
			await expect(progress).toBeEmpty();
			await expect(page.locator("#open-a")).toBeDisabled();
		},
	);
}
