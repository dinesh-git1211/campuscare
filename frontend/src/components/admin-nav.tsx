"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const items = [
  ["Dashboard", "/admin/dashboard"],
  ["Staff", "/admin/staff"],
  ["Departments", "/admin/departments"],
] as const;

export function AdminNav() {
  const path = usePathname();
  return (
    <nav aria-label="Admin" className="mb-4 flex flex-wrap gap-1 border-b">
      {items.map(([label, href]) => {
        const current = path === href || path.startsWith(href + "/");
        return (
          <Link
            key={href}
            href={href}
            aria-current={current ? "page" : undefined}
            className={`-mb-px inline-flex min-h-11 items-center border-b-2 px-3 text-sm ${
              current ? "border-primary font-semibold" : "border-transparent hover:border-border"
            }`}
          >
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
