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
		const openA = page.getByRole("button", { name: "文書 A を開く" });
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
