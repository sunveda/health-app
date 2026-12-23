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
			await expect(finish).toBeFocused();
			await expect(count).toHaveText("1");
			for (let attempt = 0; attempt < 2; attempt++) {
				await finish.click();
				await expect(status).toContainText("見本文書 A の隔離を確認");
				await expect(count).toHaveText("1");
			}
		}
		await page.getByRole("button", { name: "送信許可の期限を過ぎる" }).click();
		await expect(finish).toBeFocused();
		for (const submit of [finish, lost]) {
			await submit.click();
			await expect(status).toContainText("新しい許可が必要");
			await expect(count).toHaveText(expireFirst ? "0" : "1");
		}
	});
}
