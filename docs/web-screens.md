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

The test checks Japanese headings, navigation, viewport width and the existing response policy on each direct visit. The browser blocks and reports unexpected origins, API requests and non-GET requests. Use the separate [clinical exercise](clinical-baseline.md) and [expense walkthrough](expense-preview.md) to check actions after the initial load. These checks do not establish release or hosting approval.
