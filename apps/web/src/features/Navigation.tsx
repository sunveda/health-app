"use client";
import Link from "next/link";
import { useEffect, useRef } from "react";
import { usePathname } from "next/navigation";
const tabs = [
  ["/", "ホーム"],
  ["/health", "健康"],
  ["/expenses", "医療費"],
  ["/settings", "設定"],
] as const;
export function Navigation() {
  const path = usePathname();
  const previous = useRef(path);
  useEffect(() => {
    if (previous.current === path) return;
    previous.current = path;
    // Leave fragment targets and controls already focused by the page alone.
    const active = document.activeElement;
    if (location.hash || (active !== document.body && !active?.closest("nav")))
      return;
    document.getElementById("content")?.focus({ preventScroll: true });
  }, [path]);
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
