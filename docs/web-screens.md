# Web portal screen check

Run from the repository root after [installing the browser dependencies](development.md#web-expense-preview-and-browser-checks). Use the local production build on port 3917. The walkthrough visits the four tabs and the nested clinical example directly so each receives a new document.

```sh
corepack pnpm --filter @health-app/web build
PORTAL_CAPTURE=1 corepack pnpm --filter @health-app/web exec playwright test portal-screens.spec.ts
```

The normal browser suite runs these checks without saving images. With capture enabled, look under `apps/web/test-results` for each browser’s PNG files. Copy any evidence you need before running Playwright again. The screenshots are local review material. Keep the exercise on the synthetic build.

| Screen | Expected starting state | Capture |
| --- | --- | --- |
| ホーム | Expense example link and integration status | `home.png` |
| 健康 | Device reads unavailable, no granted scopes, sync disabled | `health.png` |
| 臨床文書のサンプル | Health remains the current section. The example uses a fictional document without a file picker | `clinical.png` |
| 医療費サンプル | Ten synthetic cases available. Opening the page downloads nothing | `expenses.png` |
| 設定 | Identity and privacy services unconfigured, card reading unavailable | `settings.png` |

At 320 × 640 with the root font size set to 200%, use the keyboard to reach the skip link followed by ホーム, 健康, 医療費 and 設定. Check the full focus outline on each link and confirm the page needs no horizontal scrolling. On 健康 and 設定, scroll to the final status. The optional `large-` screenshots show the focused Settings link on each screen.

On 医療費, change both the payment and reimbursement by the same amount. Open **元のサンプルからの変更** with Enter. The original and current values should be visible even if the total is unchanged. Check that undoing a removal restores any earlier edits to that line. With two changed lines, press Enter on **元の明細に戻す**. Only that line returns to its initial values. Focus moves to its category and the preview requires a fresh acknowledgement even when the total stays the same. To recover an earlier removal, choose **元のサンプルから復元** in the comparison. The original sample values return in their original order before any additions. To keep edits on the most recently removed line, choose **取り消して明細を戻す** immediately after removing it. A successful restoration clears that undo. Restoration is unavailable on added lines and during editing or preview. Switching samples or years clears the comparison.

To start over with the same sample, open **元のサンプルからの変更** and choose **すべての変更を取り消す**. The confirmation shows how many lines differ. Focus starts on **編集を続ける**. Choosing it or pressing Escape keeps the edits, removal undo and acknowledgement. Choose **元のサンプルに戻す** to restore all sample lines, remove added lines, clear undo and acknowledgement, and return focus to the summary. Check that the selected year and sample stay the same.

Open **元のサンプルからの変更** after editing the mixed case. Adding the missing record changes the provisional ￥6,000 to ￥15,000. The second line now contributes ￥9,000. Removing that line from the original sample instead leaves ￥6,000 and resolves the outstanding review. Check the provisional label even when the difference is zero. A missing line shows **明細なし** and a line under review shows the reason and its zero contribution. The amounts use the same synthetic evaluation as the summary.

The expense cache restoration check uses the synthetic mixed case. It simulates persisted page transitions while an amount editor, a removal undo or a preview is active. Each return must restore the saved example lines, clear edits and require a new acknowledgement. This exercises the event handler independently of a browser’s decision to cache a page. The separate Back checks cover real history navigation.

When switching tabs with Enter, focus moves to the new page’s main content. The home screen’s expense link does the same. Tab reaches the next control in the new content where available. Changing the sample keeps focus on the selector. Direct visits keep the skip link first in the keyboard order.

On each page, press Tab to reveal **本文へ移動**, then Enter to move focus to the main content. The focus outline sits inside the viewport. The next Tab reaches a control within the content on screens with interactive examples. Settings has no such control. The browser check uses the keyboard navigation mode detected for each browser.

The test checks Japanese headings, navigation, viewport width and the existing response policy on each direct visit. The browser blocks and reports unexpected origins, API requests and non-GET requests. Use the separate [clinical exercise](clinical-baseline.md) and [expense walkthrough](expense-preview.md) to check actions after the initial load. These checks do not establish release or hosting approval.
