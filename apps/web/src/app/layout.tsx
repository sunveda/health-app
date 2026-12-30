import type { Metadata } from "next";
import type { ReactNode } from "react";
import { connection } from "next/server";
import { Navigation } from "../features/Navigation";
import "./styles.css";
export const metadata: Metadata = {
  title: { default: "健康ポータル", template: "%s | 健康ポータル" },
  robots: { index: false, follow: false },
};
export default async function Layout({ children }: { children: ReactNode }) {
  await connection();
  return (
    <html lang="ja">
      <body>
        <a className="skip" href="#content">
          本文へ移動
        </a>
        <header>
          <div className="brand">健康ポータル</div>
          <Navigation />
        </header>
        <main id="content" tabIndex={-1}>
          {children}
        </main>
      </body>
    </html>
  );
}
