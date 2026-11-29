import { expect, test } from "@playwright/test";

for (const path of [
  "/",
  "/health",
  "/health/clinical-sample",
  "/expenses",
  "/settings",
  "/settings/data-deletion",
]) {
  test(`direct visits to ${path} receive a fresh document policy`, async ({
    page,
  }) => {
    const nonces = new Set<string>();
    for (let visit = 0; visit < 2; visit++) {
      const response = await page.goto(path);
      expect(response?.status()).toBe(200);
      const headers = response?.headers() ?? {};
      expect(headers["referrer-policy"]).toBe("no-referrer");
      expect(headers["x-content-type-options"]).toBe("nosniff");
      const permissions = headers["permissions-policy"].split(/,\s*/);
      expect(permissions).toEqual(
        expect.arrayContaining([
          "camera=()",
          "microphone=()",
          "geolocation=()",
        ]),
      );
      const policy = headers["content-security-policy"];
      const scripts = policy
        .split(";")
        .map((part) => part.trim())
        .find((part) => part.startsWith("script-src "));
      const nonce = scripts?.match(/'nonce-([^']+)'/)?.[1] ?? "";
      expect(nonce).toBeTruthy();
      expect(scripts).toContain("'strict-dynamic'");
      expect(policy).not.toMatch(/'unsafe-(?:inline|eval)'/);
      expect(policy).toContain("frame-ancestors 'none'");
      const inlineNonces = await page
        .locator("script:not([src])")
        .evaluateAll((nodes) =>
          nodes.map((node) => (node as HTMLScriptElement).nonce),
        );
      expect(new Set(inlineNonces)).toEqual(new Set([nonce]));
      nonces.add(nonce);
    }
    expect(nonces.size).toBe(2);
  });
}

test("framework scripts retain their immutable asset cache policy", async ({
  page,
  request,
}) => {
  await page.goto("/settings/data-deletion");
  const script = page.locator('script[src^="/_next/static/"]').first();
  const url = await script.evaluate((node: HTMLScriptElement) => node.src);
  const asset = await request.get(url);
  expect(asset.status()).toBe(200);
  expect(asset.headers()["cache-control"]).toContain("immutable");
  expect(asset.headers()["content-security-policy"]).toBeUndefined();
});
