import { AdminNav } from "@/components/admin-nav";
import { requireMe } from "@/lib/me";

// Wrong role -> /unauthorized. The role comes from the database via /api/auth/me.
export default async function Layout({ children }: { children: React.ReactNode }) {
  await requireMe({ requiredRole: "university_admin" });
  return (
    <>
      <AdminNav />
      {children}
    </>
  );
}
