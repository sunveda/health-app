import { expect, test } from "@playwright/test";

const exercise = new URL(
	"../../../docs/prototypes/clinical-transfer.html",
	import.meta.url,
).href;

for (const expireFirst of [false, true]) {
	test(`offline finalize retry with expiry before completion: ${expireFirst}`, async ({
		context,
		page,
	}) => {
		await context.setOffline(true);
		await page.goto(exercise);
		const finish = page.getByRole("button", { name: "送信完了を確認する" });
		const lost = page.getByRole("button", {
			name: "完了通知の応答が届かない状態を試す",
		});
		const status = page.getByRole("status");
		const count = page.locator("#count");
		await expect(count).toHaveText("0");
		if (!expireFirst) {
			await lost.click();
			await expect(status).toContainText("応答が届きませんでした");
			await expect(page.locator("#lookup")).toBeFocused();
			await expect(count).toHaveText("1");
			for (let attempt = 0; attempt < 2; attempt++) {
				await finish.click();
				await expect(status).toContainText("見本文書 A の隔離を確認");
				await expect(count).toHaveText("1");
			}
		}
		await page.getByRole("button", { name: "送信許可の期限を過ぎる" }).click();
		await expect(finish).toBeFocused();
		for (const submit of [
			finish,
			lost,
			page.locator("#lookup"),
			page.locator("#missed"),
		]) {
			await submit.click();
			await expect(status).toContainText("新しい許可が必要");
			await expect(count).toHaveText(expireFirst ? "0" : "1");
		}
	});
}

for (const size of ["7（不足）", "9（超過）"]) {
	test(`rejected size ${size} stays out of quarantine through cleanup and retry`, async ({
		context,
		page,
	}) => {
		await context.setOffline(true);
		const traffic: string[] = [];
		page.on("request", (request) => {
			if (/^https?:/.test(request.url())) traffic.push(request.url());
		});
		await page.setViewportSize({ width: 320, height: 640 });
		await page.goto(exercise);
		await page.addStyleTag({ content: "html{font-size:200% !important}" });
		const control = (name: string) =>
			page.getByRole("button", { name, exact: true });
		const finish = control("送信完了を確認する");
		const status = page.getByRole("status");
		const state = page.locator("#cleanup-state");
		const count = page.locator("#count");
		await expect(state).toBeHidden();
		await page.getByRole("radio", { name: size }).check();
		await control("完了通知の応答が届かない状態を試す").click();
		await expect(status).toContainText("応答が届きませんでした");
		await expect(count).toHaveText("0");
		await expect(
			page.getByRole("radio", { name: "8（予定どおり）" }),
		).toBeDisabled();
		await expect(state).toContainText("削除中");
		await finish.click();
		await expect(status).toHaveText("文書を受け付けられませんでした。");
		await control("削除を中断する").click();
		const retry = control("削除を再試行する");
		await expect(retry).toBeFocused();
		await finish.click();
		await expect(state).toContainText("再試行が必要");
		if (size.startsWith("7")) {
			await control("送信許可の期限を過ぎる").click();
			await finish.click();
			await expect(status).toContainText("新しい許可が必要");
		}
		await retry.click();
		await expect(finish).toBeFocused();
		await expect(retry).toBeDisabled();
		await finish.click();
		await expect(status).toContainText(
			size.startsWith("7") ? "新しい許可が必要" : "受け付けられません",
		);
		await expect(count).toHaveText("0");
		await expect(state).toHaveText("受信データを削除しました。");
		expect(
			await page.evaluate(
				() => document.documentElement.scrollWidth <= innerWidth,
			),
		).toBe(true);
		expect(traffic).toEqual([]);
	});
}

for (const change of ["サインアウト", "別の利用者に切り替える"]) {
	for (const stage of ["before", "lost", "rejected"]) {
		test(`transfer grant remains invalid after ${change} at ${stage}`, async ({
			context,
			page,
		}) => {
			await context.setOffline(true);
			const requests: string[] = [];
			page.on("request", (request) => {
				if (/^https?:/.test(request.url())) requests.push(request.url());
			});
			await page.setViewportSize({ width: 320, height: 640 });
			await page.goto(exercise);
			await page.addStyleTag({ content: "html{font-size:200% !important}" });
			const button = (name: string) =>
				page.getByRole("button", { name, exact: true });
			const count = page.locator("#count");
			const status = page.getByRole("status");
			if (stage === "rejected")
				await page.getByRole("radio", { name: "7（不足）" }).check();
			if (stage !== "before")
				await button("完了通知の応答が届かない状態を試す").click();
			if (stage === "rejected") await button("削除を中断する").click();
			await button(change).click();
			await expect(count).toBeHidden();
			await expect(page.locator("#cleanup")).toBeHidden();
			await expect(page.locator("main")).not.toContainText(
				"応答が届きませんでした",
			);
			await expect(page.locator("body")).not.toContainText(
				/文書 A|隔離中|削除中/,
				{ useInnerText: true },
			);
			const retry = button("前の送信許可で再試行する");
			await expect(retry).toBeFocused();
			await retry.click();
			const denied = "前の送信許可は使えません。新しい許可が必要です。";
			await expect(status).toHaveText(denied);
			await button("本人に戻る").click();
			const confirm = button("送信完了を確認する");
			await expect(confirm).toBeFocused();
			await confirm.click();
			await expect(status).toHaveText(denied);
			await expect(count).toHaveText(stage === "lost" ? "1" : "0");
			if (stage === "rejected") {
				await button("削除を再試行する").click();
				await expect(page.locator("#cleanup-state")).toHaveText(
					"受信データを削除しました。",
				);
			}
			expect(
				await page.evaluate(
					() => document.documentElement.scrollWidth <= innerWidth,
				),
			).toBe(true);
			expect(requests).toEqual([]);
		});
	}
}

for (const expiry of [true, false]) {
	test(`discard unfinished transfer after expiry or session loss: ${expiry}`, async ({
		context,
		page,
	}) => {
		await context.setOffline(true);
		const requests: string[] = [];
		page.on("request", (r) => {
			if (/^https?:/.test(r.url())) requests.push(r.url());
		});
		await page.setViewportSize({ width: 320, height: 640 });
		await page.goto(exercise);
		await page.addStyleTag({ content: "html{font-size:200% !important}" });
		const click = (id: string) => page.locator(`#${id}`).click();
		const discard = page.locator("#discard");
		const state = page.locator("#cleanup-state");
		await expect(discard).toBeHidden();
		if (expiry) await click("expire");
		else {
			await click("leave");
			await expect(discard).toBeHidden();
			await click("return");
		}
		await discard.click();
		await expect(page.locator("#keep")).toBeFocused();
		await click("keep");
		await expect(discard).toBeFocused();
		await expect(state).toBeHidden();
		await discard.click();
		await click("switch-user");
		await expect(page.locator("#choice")).toBeHidden();
		await click("return");
		await expect(page.locator("#choice")).toBeHidden();
		await discard.click();
		await click("confirm");
		await expect(page.locator("#interrupt")).toBeFocused();
		await click("interrupt");
		await click("leave");
		await expect(state).toBeHidden();
		await click("retry-old");
		await expect(page.getByRole("status")).toContainText(
			"前の送信許可は使えません",
		);
		await click("return");
		await expect(state).toContainText("再試行が必要");
		await click("finish");
		await expect(page.getByRole("status")).toContainText("完了できません");
		await click("remove");
		await click("lost");
		await expect(state).toHaveText("受信データを削除しました。");
		await expect(discard).toBeHidden();
		await expect(page.locator("#count")).toHaveText("0");
		expect(
			await page.evaluate(
				() => document.documentElement.scrollWidth <= innerWidth,
			),
		).toBe(true);
		await page.reload();
		if (!expiry) await page.getByRole("radio", { name: "7（不足）" }).check();
		await click("lost");
		await click("expire");
		await expect(discard).toBeHidden();
		await expect(page.locator("#count")).toHaveText(expiry ? "1" : "0");
		expect(requests).toEqual([]);
	});
}

for (const stage of ["discard", "lost", "cleanup"]) {
	test(`leaving the transfer exercise retires the session during ${stage}`, async ({
		page,
		context,
	}) => {
		await context.setOffline(true);
		await page.setViewportSize({ width: 320, height: 780 });
		await page.goto(exercise);
		if (stage === "discard") {
			await page.locator("#expire").click();
			await page.locator("#discard").click();
			await expect(page.locator("#choice")).toBeVisible();
		} else {
			if (stage === "cleanup") await page.locator('input[value="7"]').check();
			await page.locator("#lost").click();
			if (stage === "cleanup") await page.locator("#interrupt").click();
		}
		await page.evaluate((stage) => {
			if (stage === "discard") {
				Object.defineProperty(document, "hidden", {
					configurable: true,
					value: true,
				});
				document.dispatchEvent(new Event("visibilitychange"));
				document.getElementById("return")?.click();
				if (!document.getElementById("owner")?.hidden)
					throw Error("Returned in background");
				Reflect.deleteProperty(document, "hidden");
				document.dispatchEvent(new Event("visibilitychange"));
			} else if (stage === "lost") {
				window.dispatchEvent(new Event("pagehide"));
			} else {
				window.dispatchEvent(
					new PageTransitionEvent("pageshow", { persisted: true }),
				);
			}
			for (const id of [
				"finish",
				"expire",
				"confirm",
				"remove",
				"missed",
				"lookup",
			])
				document.getElementById(id)?.click();
		}, stage);
		await expect(page.locator("#session")).toHaveText("サインアウト中");
		await expect(page.locator("#owner")).toBeHidden();
		await expect(page.locator("#cleanup")).toBeHidden();
		await expect(page.getByRole("status")).toHaveText(
			"利用者の状態が変わりました。前の送信許可は無効です。",
		);
		await page.locator("#return").click();
		await expect(page.locator("#choice")).toBeHidden();
		await expect(page.locator("#count")).toHaveText(
			stage === "lost" ? "1" : "0",
		);
		await page.locator("#finish").click();
		await expect(page.getByRole("status")).toHaveText(
			"前の送信許可は使えません。新しい許可が必要です。",
		);
		if (stage === "discard") {
			await page
				.locator("#confirm")
				.evaluate((e) => (e as HTMLButtonElement).click());
			await expect(page.locator("#cleanup")).toBeHidden();
			await page.locator("#discard").click();
			await expect(page.locator("#keep")).toBeFocused();
		} else if (stage === "cleanup") {
			await expect(page.locator("#cleanup-state")).toContainText(
				"再試行が必要",
			);
			await page.locator("#remove").click();
			await expect(page.locator("#cleanup-state")).toHaveText(
				"受信データを削除しました。",
			);
		} else await expect(page.locator("#discard")).toBeHidden();
	});
}

for (const size of ["8", "7"]) {
	test(`check a missing request and recover a receipt without resending size ${size}`, async ({
		context,
		page,
	}) => {
		const requests: string[] = [];
		page.on("request", (r) => {
			if (/^https?:/.test(r.url())) requests.push(r.url());
		});
		await context.setOffline(true);
		await page.setViewportSize({ width: 320, height: 700 });
		await page.goto(exercise);
		const lookup = page.getByRole("button", {
			name: "再送せずに完了記録を見る",
		});
		const status = page.getByRole("status");
		const count = page.locator("#count");
		const click = (id: string) => page.locator(`#${id}`).click();
		await click("missed");
		const message = (await status.textContent()) ?? "";
		await expect(status).toContainText("応答が届きませんでした");
		await expect(lookup).toBeFocused();
		await lookup.press("Enter");
		await expect(status).toHaveText("この送信の完了記録はありません。");
		await expect(count).toHaveText("0");
		await expect(page.locator("#cleanup")).toBeHidden();
		const radio = page.locator(`input[value="${size}"]`);
		await expect(radio).toBeEnabled();
		await radio.check();
		await click("lost");
		await expect(status).toHaveText(message);
		if (size === "7") await click("interrupt");
		for (const retry of [false, true]) {
			if (retry) await click("missed");
			await lookup.click();
			await expect(status).toContainText(
				size === "8" ? "検査待ち" : "受け付けられません",
			);
			await expect(radio).toBeDisabled();
			await expect(count).toHaveText(size === "8" ? "1" : "0");
			if (size === "7")
				await expect(page.locator("#cleanup-state")).toContainText(
					"再試行が必要",
				);
		}
		await click("switch-user");
		await expect(lookup).toBeHidden();
		await click("return");
		await lookup.click();
		await expect(status).toHaveText(
			"前の送信許可は使えません。新しい許可が必要です。",
		);
		expect(
			await page.evaluate(() => document.documentElement.scrollWidth),
		).toBe(320);
		expect(requests).toEqual([]);
	});
}

for (const size of ["8", "7"]) {
	test(`a delayed empty record cannot overwrite a newer completion for size ${size}`, async ({
		page,
		context,
	}) => {
		await context.setOffline(true);
		const traffic: string[] = [];
		page.on("request", (r) => {
			if (/^https?:/.test(r.url())) traffic.push(r.url());
		});
		await page.setViewportSize({ width: 320, height: 760 });
		await page.goto(exercise);
		const click = (id: string) => page.locator(`#${id}`).click();
		const status = page.getByRole("status");
		await page.locator(`input[value="${size}"]`).check();
		await click("hold");
		await expect(page.locator("#deliver")).toBeFocused();
		await click("finish");
		const message = (await status.textContent()) ?? "";
		expect(message).toContain(size === "8" ? "検査待ち" : "受け付けられません");
		if (size === "7") await click("interrupt");
		await click("deliver");
		await expect(status).toHaveText(message);
		await expect(page.locator("#delay-note")).toContainText("古い応答を破棄");
		await expect(page.locator("#hold")).toBeFocused();
		await click("lost");
		await click("hold");
		await click("deliver");
		await expect(status).toHaveText(message);
		await expect(page.locator("#count")).toHaveText(size === "8" ? "1" : "0");
		if (size === "7")
			await expect(page.locator("#cleanup-state")).toContainText(
				"再試行が必要",
			);
		expect(
			await page.evaluate(() => document.documentElement.scrollWidth),
		).toBe(320);
		expect(traffic).toEqual([]);
	});
}
for (const action of [
	"expire",
	"switch-user",
	"leave",
	"pagehide",
	"lookup",
	"missed",
	"size",
]) {
	test(`pending completion lookup is invalidated by ${action}`, async ({
		page,
		context,
	}) => {
		await context.setOffline(true);
		await page.goto(exercise);
		const click = (id: string) => page.locator(`#${id}`).click();
		if (action !== "size") await click("lost");
		await click("hold");
		if (action === "pagehide")
			await page.evaluate(() => window.dispatchEvent(new Event("pagehide")));
		else if (action === "size") await page.locator('input[value="7"]').check();
		else await click(action);
		if (["lookup", "missed", "size"].includes(action)) {
			const current = (await page.getByRole("status").textContent()) ?? "";
			await click("deliver");
			await expect(page.locator("#delay-note")).toContainText("古い応答を破棄");
			await expect(page.getByRole("status")).toHaveText(current);
		} else {
			if (action !== "expire") await click("return");
			await expect(page.locator("#deliver")).toBeHidden();
			await expect(page.locator("#hold")).toBeDisabled();
			await page
				.locator("#deliver")
				.evaluate((el) => (el as HTMLButtonElement).click());
			await expect(page.locator("#delay-note")).toBeEmpty();
			await expect(page.getByRole("status")).not.toContainText("検査待ち");
		}
		await expect(page.locator("#count")).toHaveText(
			action === "size" ? "0" : "1",
		);
	});
}

for (const origin of ["rejected", "discarded"]) {
	test(`a cleanup check distinguishes a missed request from a lost reply after ${origin} transfer`, async ({
		context,
		page,
	}) => {
		const requests: string[] = [];
		page.on("request", (r) => {
			if (/^https?:/.test(r.url())) requests.push(r.url());
		});
		await context.setOffline(true);
		await page.setViewportSize({ width: 320, height: 700 });
		await page.goto(exercise);
		await page.addStyleTag({ content: "html {font-size:200% !important}" });
		const click = (id: string) => page.locator(`#${id}`).click();
		if (origin === "rejected") {
			await page.locator('input[value="9"]').check();
			await click("finish");
		} else {
			await click("expire");
			await click("discard");
			await click("confirm");
		}
		const state = page.locator("#cleanup-state");
		const check = page.locator("#cleanup-check");
		const remove = page.locator("#remove");
		await click("cleanup-missed");
		const unknown = (await state.textContent()) ?? "";
		await expect(state).toContainText("削除結果を確認できません");
		await expect(check).toBeFocused();
		await expect(remove).toBeDisabled();
		await check.press("Enter");
		await expect(remove).toBeFocused();
		await expect(state).toContainText("再試行が必要");
		await click("cleanup-lost");
		await expect(state).toHaveText(unknown);
		await click("switch-user");
		await expect(page.locator("#cleanup")).toBeHidden();
		await check.evaluate((el) => (el as HTMLButtonElement).click());
		await click("return");
		await expect(state).toHaveText(unknown);
		await check.press("Enter");
		await expect(state).toHaveText("受信データを削除しました。");
		await expect(page.locator("#finish")).toBeFocused();
		await expect(check).toBeHidden();
		await expect(remove).toBeDisabled();
		await expect(page.locator("#uncertain")).toBeHidden();
		await click("finish");
		await expect(page.locator("#count")).toHaveText("0");
		await expect(page.getByRole("status")).not.toContainText("検査待ち");
		expect(
			await page.evaluate(() => document.documentElement.scrollWidth),
		).toBe(320);
		expect(requests).toEqual([]);
	});
}

for (const origin of ["discarded", "rejected"]) {
	test(`delayed cleanup checks stay read-only and retire after a session change for ${origin}`, async ({
		page,
		context,
	}) => {
		await context.setOffline(true);
		await page.setViewportSize({ width: 320, height: 800 });
		await page.goto(exercise);
		await page.addStyleTag({ content: "html {font-size:200% !important}" });
		const click = (id: string) => page.locator("#" + id).click();
		if (origin === "rejected") {
			await page.locator('input[value="7"]').check();
			await click("finish");
		} else {
			await click("expire");
			await click("discard");
			await click("confirm");
		}
		const state = page.locator("#cleanup-state");
		const deliver = page.locator("#cleanup-deliver");
		const remove = page.locator("#remove");
		const check = page.locator("#cleanup-check");
		const note = page.locator("#cleanup-note");
		await click("cleanup-missed");
		await click("cleanup-hold");
		await expect(deliver).toBeFocused();
		await expect(remove).toBeDisabled();
		await expect(note).toContainText("再送していません");
		await click("switch-user");
		await expect(note).toBeEmpty();
		await click("return");
		await expect(deliver).toBeHidden();
		await deliver.evaluate((el) => (el as HTMLButtonElement).click());
		await expect(state).toContainText("確認できません");
		await expect(remove).toBeDisabled();
		await click("cleanup-hold");
		await deliver.press("Enter");
		await expect(remove).toBeFocused();
		await expect(state).toContainText("再試行が必要");
		await click("cleanup-lost");
		await click("cleanup-hold");
		await page.evaluate(() => window.dispatchEvent(new Event("pagehide")));
		await click("return");
		await expect(deliver).toBeHidden();
		await expect(check).toBeVisible();
		await click("cleanup-hold");
		await deliver.press("Enter");
		await expect(state).toHaveText("受信データを削除しました。");
		await expect(remove).toBeDisabled();
		await expect(page.locator("#count")).toHaveText("0");
		expect(
			await page.evaluate(() => document.documentElement.scrollWidth),
		).toBe(320);
	});
}

for (const again of ["completed", "unknown"]) {
	test(`a delayed missed cleanup cannot overwrite a newer ${again} removal`, async ({
		page,
		context,
	}) => {
		await context.setOffline(true);
		await page.goto(exercise);
		const click = (id: string) => page.locator("#" + id).click();
		await page.locator('input[value="9"]').check();
		await click("finish");
		await click("cleanup-missed");
		await click("cleanup-hold");
		await click("cleanup-check");
		await click(again === "completed" ? "remove" : "cleanup-lost");
		const state = page.locator("#cleanup-state");
		const before = (await state.textContent()) ?? "";
		await click("cleanup-deliver");
		await expect(state).toHaveText(before);
		await expect(page.locator("#cleanup-note")).toContainText(
			"古い削除結果を破棄",
		);
		await expect(page.locator("#remove")).toBeDisabled();
		if (again === "unknown") {
			await expect(page.locator("#cleanup-check")).toBeFocused();
			await click("cleanup-hold");
			await click("expire");
			await click("cleanup-deliver");
		}
		await expect(state).toHaveText("受信データを削除しました。");
		await expect(page.locator("#finish")).toBeFocused();
		await expect(page.locator("#count")).toHaveText("0");
	});
}

for (const origin of ["missed", "lost"]) {
	test(
		"transfer lookup timeout preserves the " +
			origin +
			" outcome without another completion",
		async ({ page, context }) => {
			await context.setOffline(true);
			await page.setViewportSize({ width: 320, height: 820 });
			await page.goto(exercise);
			const press = (id: string) => page.locator("#" + id).press("Enter");
			await press(origin);
			const status = page.getByRole("status");
			const before = await status.innerText();
			await press("hold");
			await press("lookup-timeout");
			await expect(page.locator("#lookup")).toBeFocused();
			await expect(page.locator("#lookup-timeout")).toBeHidden();
			await expect(page.locator("#delay-note")).toContainText("時間切れ");
			await expect(status).toHaveText(before);
			await press("lookup");
			await expect(status).toContainText(
				origin === "lost" ? "隔離を確認" : "完了記録はありません",
			);
			const current = await status.innerText();
			await press("deliver");
			await expect(status).toHaveText(current);
			await expect(page.locator("#count")).toHaveText(
				origin === "lost" ? "1" : "0",
			);
			await expect(page.locator("#delay-note")).toContainText("古い応答");
			await press("hold");
			await press("expire");
			await expect(page.locator("#lookup-timeout")).toBeHidden();
			await expect(page.locator("#deliver")).toBeHidden();
		},
	);
	test(
		"cleanup status timeout preserves a " +
			origin +
			" request until a fresh lookup",
		async ({ page, context }) => {
			await context.setOffline(true);
			await page.setViewportSize({ width: 320, height: 820 });
			await page.goto(exercise);
			const press = (id: string) => page.locator("#" + id).press("Enter");
			await page.locator('input[value="7"]').check();
			await press("finish");
			await press("cleanup-" + origin);
			const state = page.locator("#cleanup-state");
			const before = await state.innerText();
			await press("cleanup-hold");
			expect(
				await page.evaluate(() => document.documentElement.scrollWidth),
			).toBe(320);
			await press("cleanup-timeout");
			await expect(page.locator("#cleanup-check")).toBeFocused();
			await expect(page.locator("#cleanup-timeout")).toBeHidden();
			await expect(page.locator("#cleanup-note")).toContainText("時間切れ");
			await expect(state).toHaveText(before);
			await expect(page.locator("#remove")).toBeDisabled();
			await press("cleanup-check");
			await expect(state).toContainText(
				origin === "lost" ? "削除しました" : "再試行が必要",
			);
			const current = await state.innerText();
			await press("cleanup-deliver");
			await expect(state).toHaveText(current);
			await expect(page.locator("#cleanup-note")).toContainText("古い削除結果");
			if (origin === "lost")
				await expect(page.locator("#remove")).toBeDisabled();
			else await expect(page.locator("#remove")).toBeEnabled();
			await expect(page.locator("#count")).toHaveText("0");
		},
	);
}

for (const stage of ["accepted", "cleanup", "choice", "away"]) {
	test(`restart isolates the next offline example from ${stage}`, async ({
		context,
		page,
	}) => {
		await context.setOffline(true);
		const requests: string[] = [];
		page.on("request", (r) => {
			if (/^https?:/.test(r.url())) requests.push(r.url());
		});
		await page.goto(exercise);
		const press = (id: string) => page.locator("#" + id).click();
		const restart = page.getByRole("button", {
			name: "見本を最初からやり直す",
		});
		const count = page.locator("#count");
		const status = page.getByRole("status");
		if (stage === "cleanup") {
			await page.locator('[value="7"]').check();
			await press("lost");
			await press("cleanup-missed");
			await press("cleanup-hold");
		} else if (stage === "choice") {
			await press("expire");
			await press("discard");
			await expect(page.locator("#choice")).toBeVisible();
		} else {
			await press("lost");
			await press("hold");
			await expect(count).toHaveText("1");
			if (stage === "away") await press("switch-user");
		}
		const stale = await page.locator("main").evaluateHandle((root) => root);
		await restart.focus();
		await page.keyboard.press("Enter");
		await expect(page.locator('[value="8"]')).toBeFocused();
		await expect(status).toContainText("新しい見本");
		await stale.evaluate((root) => {
			for (const id of [
				"deliver",
				"cleanup-deliver",
				"confirm",
				"finish",
				"leave",
				"restart",
			]) {
				root.querySelector<HTMLButtonElement>("#" + id)?.click();
			}
		});
		await stale.dispose();
		await expect(page.locator("#session")).toHaveText("本人");
		await expect(page.locator("#permission")).toHaveText("有効");
		await expect(page.locator('[value="8"]')).toBeChecked();
		await expect(page.locator("#sizes")).toBeEnabled();
		for (const id of [
			"choice",
			"discard",
			"cleanup",
			"deliver",
			"cleanup-deliver",
			"lookup-timeout",
			"cleanup-timeout",
		]) {
			await expect(page.locator("#" + id)).toBeHidden();
		}
		await expect(count).toHaveText("0");
		await press("lookup");
		await expect(status).toContainText("記録はありません");
		await press("finish");
		await expect(count).toHaveText("1");
		await restart.click();
		await expect(count).toHaveText("0");
		await page.evaluate(() => window.dispatchEvent(new Event("pagehide")));
		await expect(page.locator("#owner")).toBeHidden();
		await press("return");
		await press("finish");
		await expect(status).toContainText("新しい許可が必要");
		await expect(count).toHaveText("0");
		expect(requests).toEqual([]);
	});
}
