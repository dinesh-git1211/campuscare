"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

type Items = readonly (readonly [label: string, href: string])[];

// Sub-navigation shared by the portals. The most specific matching link is marked as current.
export function SectionNav({ label, items }: { label: string; items: Items }) {
  const path = usePathname();
  const current = items
    .map(([, href]) => href)
    .filter((href) => path === href || path.startsWith(href + "/"))
    .sort((a, b) => b.length - a.length)[0];
  return (
    <nav aria-label={label} className="mb-4 flex flex-wrap gap-1 border-b">
      {items.map(([text, href]) => (
        <Link
          key={href}
          href={href}
          aria-current={href === current ? "page" : undefined}
          className={`-mb-px inline-flex min-h-11 items-center border-b-2 px-3 text-sm ${
            href === current ? "border-primary font-semibold" : "border-transparent hover:border-border"
          }`}
        >
          {text}
        </Link>
      ))}
    </nav>
  );
}

const adminItems = [
  ["Dashboard", "/admin/dashboard"],
  ["Staff", "/admin/staff"],
  ["Departments", "/admin/departments"],
] as const;

export function AdminNav() {
  return <SectionNav label="Admin" items={adminItems} />;
}
