import { expect, test } from "@playwright/test";
import { navigationKey } from "./navigation-key";

const screens = [
	["/", "ホーム", "ホーム", "home"],
	["/health", "健康", "健康", "health"],
	["/health/clinical-sample", "臨床文書のサンプル", "健康", "clinical"],
	["/expenses", "医療費サンプル", "医療費", "expenses"],
	["/settings", "設定", "設定", "settings"],
] as const;

test("each portal document opens locally with the expected tab and response policy", async ({
	page,
	baseURL,
}, info) => {
	const nextKey = await navigationKey(page);
	const unexpected: string[] = [];
	const nonces = new Set<string>();
	page.on("pageerror", () => unexpected.push("page error"));
	page.on("filechooser", () => unexpected.push("file chooser"));
	page.on("download", () => unexpected.push("download"));
	await page.route("**/*", (route) => {
		const request = route.request();
		const url = new URL(request.url());
		if (
			url.origin !== baseURL ||
			request.method() !== "GET" ||
			url.pathname.startsWith("/api/")
		) {
			unexpected.push("unexpected request");
			return route.abort();
		}
		return route.continue();
	});
	for (const [path, heading, tab, name] of screens) {
		await test.step(path, async () => {
			const response = await page.goto(path);
			expect(response?.status()).toBe(200);
			const headers = response?.headers() ?? {};
			expect(headers["referrer-policy"]).toBe("no-referrer");
			const policy = headers["content-security-policy"] ?? "";
			for (const rule of [
				"default-src 'self'",
				"frame-ancestors 'none'",
				"object-src 'none'",
				"form-action 'none'",
				"base-uri 'none'",
			]) {
				expect(policy.split(";").map((part) => part.trim())).toContain(rule);
			}
			const nonce =
				policy.match(
					/script-src 'self' 'nonce-([^']+)' 'strict-dynamic'/,
				)?.[1] ?? "";
			expect(nonce).toBeTruthy();
			expect(nonces.has(nonce)).toBe(false);
			nonces.add(nonce);
			expect(policy).not.toMatch(/unsafe-inline|unsafe-eval/);
			expect(
				await page
					.locator("script[nonce]")
					.first()
					.evaluate((node) => (node as HTMLScriptElement).nonce),
			).toBe(nonce);
			await expect(page.locator("html")).toHaveAttribute("lang", "ja");
			await expect(page.getByRole("heading", { level: 1 })).toHaveText(heading);
			const active = page.locator("nav a[aria-current]");
			await expect(active).toHaveText(tab);
			await expect(active).toHaveAttribute(
				"aria-current",
				name === "clinical" ? "location" : "page",
			);
			await expect(page.locator('input[type="file"]')).toHaveCount(0);
			if (name === "health") {
				await expect(page.locator("dd")).toHaveText([
					"この端末では利用できません",
					"未確認",
					"無効",
					"未設定",
					"なし",
					"未設定",
				]);
			}
			if (name === "settings") {
				await expect(page.locator("dd")).toHaveText([
					"未設定",
					"この端末では利用できません",
					"未設定",
					"未設定",
					"未設定",
				]);
			}
			if (name === "expenses")
				await expect(
					page
						.getByRole("combobox", { name: "サンプルを選択", exact: true })
						.locator("option"),
				).toHaveCount(10);
			expect(
				await page.evaluate(
					() => document.documentElement.scrollWidth <= window.innerWidth,
				),
			).toBe(true);
			if (process.env.PORTAL_CAPTURE === "1") {
				await page.screenshot({
					path: info.outputPath(name + ".png"),
					fullPage: true,
					animations: "disabled",
				});
			}
			const skip = page.getByRole("link", { name: "本文へ移動" });
			await page.keyboard.press(nextKey);
			await expect(skip).toBeFocused();
			await expect(skip).toBeInViewport();
			await page.keyboard.press("Enter");
			const content = page.getByRole("main");
			await expect(content).toBeFocused();
			await expect(content).toHaveAttribute("tabindex", "-1");
			await expect(content.getByRole("heading", { level: 1 })).toBeInViewport();
			if (name !== "settings") {
				await page.keyboard.press(nextKey);
				await expect(content.locator(":focus")).toHaveCount(1);
			}
		});
	}
	expect(unexpected).toEqual([]);
});

test("keyboard links stay visible on all five screens at double text size", async ({
	page,
}, info) => {
	await page.setViewportSize({ width: 320, height: 640 });
	const nextKey = await navigationKey(page);
	for (const [path, heading, , name] of screens) {
		await test.step(path, async () => {
			await page.goto(path);
			await page.evaluate(() => {
				document.documentElement.style.fontSize = "200%";
			});
			await expect(page.getByRole("heading", { level: 1 })).toHaveText(heading);
			expect(
				await page.evaluate(() => document.documentElement.scrollWidth),
			).toBeLessThanOrEqual(320);
			const nav = page.getByRole("navigation");
			const links = [
				page.getByRole("link", { name: "本文へ移動" }),
				...["ホーム", "健康", "医療費", "設定"].map((label) =>
					nav.getByRole("link", { name: label, exact: true }),
				),
			];
			for (const link of links) {
				await page.keyboard.press(nextKey);
				await expect(link).toBeFocused();
				await expect(link).toBeInViewport({ ratio: 1 });
				expect(
					await link.evaluate((node) => {
						const box = node.getBoundingClientRect();
						const style = getComputedStyle(node);
						const ring =
							Number.parseFloat(style.outlineWidth) +
							Number.parseFloat(style.outlineOffset);
						return (
							style.outlineStyle !== "none" &&
							box.left >= ring &&
							box.top >= ring &&
							box.right + ring <= innerWidth &&
							box.bottom + ring <= innerHeight
						);
					}),
				).toBe(true);
			}
			if (process.env.PORTAL_CAPTURE === "1") {
				await page.screenshot({
					path: info.outputPath(`large-${name}.png`),
					fullPage: true,
					animations: "disabled",
				});
			}
			if (name === "health" || name === "settings") {
				const last = page.locator("dd").last();
				await last.scrollIntoViewIfNeeded();
				await expect(last).toBeInViewport({ ratio: 1 });
			}
		});
	}
});

test("client navigation places focus in the destination without refocusing on local edits", async ({
	page,
}) => {
	const nextKey = await navigationKey(page);
	await page.goto("/");
	const content = page.getByRole("main");
	const nav = page.getByRole("navigation");
	await expect(content).not.toBeFocused();
	for (const [path, heading] of [
		screens[1],
		screens[4],
		screens[3],
		screens[0],
	]) {
		const tab = nav.locator('a[href="' + path + '"]');
		await tab.focus();
		await page.keyboard.press("Enter");
		await expect(page).toHaveURL(path);
		await expect(tab).toHaveAttribute("aria-current", "page");
		await expect(content).toBeFocused();
		await expect(
			content.getByRole("heading", { level: 1, name: heading, exact: true }),
		).toBeInViewport();
		if (path !== "/settings") {
			await page.keyboard.press(nextKey);
			await expect(content.locator(":focus")).toHaveCount(1);
		}
	}
	const example = content.getByRole("link", { name: "医療費サンプルを開く" });
	await expect(example).toBeFocused();
	await page.keyboard.press("Enter");
	await expect(page).toHaveURL("/expenses");
	await expect(content).toBeFocused();
	const select = page.getByRole("combobox", {
		name: "サンプルを選択",
		exact: true,
	});
	await select.focus();
	await select.selectOption("SYNTH-CASE-empty");
	await expect(
		page.getByText("このサンプルには明細がありません。"),
	).toBeVisible();
	await expect(select).toBeFocused();
});
