"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
const tabs = [
  ["/", "ホーム"],
  ["/health", "健康"],
  ["/expenses", "医療費"],
  ["/settings", "設定"],
] as const;
export function Navigation() {
  const path = usePathname();
  return (
    <nav aria-label="メインナビゲーション">
      {tabs.map(([href, label]) => (
        <Link
          href={href}
          key={href}
          prefetch={false}
          aria-current={
            path === href
              ? "page"
              : href !== "/" && path.startsWith(href + "/")
                ? "location"
                : undefined
          }
        >
          {label}
        </Link>
      ))}
    </nav>
  );
}
