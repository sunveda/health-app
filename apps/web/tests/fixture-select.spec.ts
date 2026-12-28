import { expect, test, type Locator } from "@playwright/test";

test("long fixture choices stay readable at double text size without horizontal scrolling", async ({
  page,
}) => {
  const portrait = { width: 320, height: 480 };
  await page.setViewportSize(portrait);
  async function open(path: string) {
    await page.goto(path);
    await page.evaluate(() => {
      document.documentElement.style.fontSize = "200%";
    });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(320);
  }
  async function checkChoice(select: Locator, value: string, label: string) {
    await select.focus();
    await select.selectOption(value);
    const full = select.locator("..").locator(".selected-choice");
    await expect(full).toHaveAttribute("aria-hidden", "true");
    await expect(full).toHaveText(label);
    await expect(full).toBeVisible();
    for (const size of [{ width: 480, height: 320 }, portrait]) {
      await page.setViewportSize(size);
      await expect(select).toBeFocused();
      await expect(select).toHaveValue(value);
      await expect(full).toHaveText(label);
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBe(size.width);
      expect(
        await select.evaluate((el) => {
          const box = el.closest("dialog") ?? document.documentElement;
          return (
            box.scrollWidth <= box.clientWidth &&
            el.getBoundingClientRect().right <= window.innerWidth
          );
        }),
      ).toBe(true);
    }
  }
  await open("/expenses");
  const sample = page.getByRole("combobox", {
    name: "サンプルを選択",
    exact: true,
  });
  await checkChoice(sample, "SYNTH-CASE-unknown-category", "区分を確認する例");
  await checkChoice(
    page.getByRole("combobox", { name: "サンプルの区分（SYNTH-LINE-007）" }),
    "otc_supplement",
    "市販のサプリメント",
  );
  await sample.selectOption("SYNTH-CASE-empty");
  await page
    .getByRole("button", { name: "サンプル明細を追加", exact: true })
    .click();
  await checkChoice(
    page
      .getByRole("dialog")
      .getByRole("combobox", { name: "サンプルの区分", exact: true }),
    "otc_supplement",
    "市販のサプリメント",
  );
  await open("/health/clinical-sample");
  await checkChoice(
    page.getByRole("combobox", { name: "サンプルの利用者", exact: true }),
    "other",
    "別の架空の利用者 B",
  );
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "100%";
  });
  await expect(page.locator(".selected-choice")).toBeHidden();
});
