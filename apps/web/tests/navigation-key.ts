import { expect, type Page } from "@playwright/test";

// Determine the browser's keyboard mode on an isolated page before loading
// the portal. Some WebKit profiles skip links and buttons with plain Tab.
export async function navigationKey(page: Page) {
  await page.setContent("<input><button>Action</button><input>");
  const fields = page.getByRole("textbox");
  await fields.first().focus();
  await page.keyboard.press("Tab");
  if (await fields.last().evaluate((node) => node === document.activeElement)) {
    await fields.first().focus();
    await page.keyboard.press("Alt+Tab");
    await expect(page.getByRole("button")).toBeFocused();
    return "Alt+Tab";
  }
  await expect(page.getByRole("button")).toBeFocused();
  return "Tab";
}
