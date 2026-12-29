import { SectionNav } from "@/components/admin-nav";
import { requireMe } from "@/lib/me";

const items = [
  ["Dashboard", "/student/dashboard"],
  ["New complaint", "/student/complaints/new"],
  ["My complaints", "/student/complaints"],
] as const;

// Wrong role -> /unauthorized. The role comes from the database via /api/auth/me.
export default async function Layout({ children }: { children: React.ReactNode }) {
  await requireMe({ requiredRole: "student" });
  return (
    <>
      <SectionNav label="Student" items={items} />
      {children}
    </>
  );
}
