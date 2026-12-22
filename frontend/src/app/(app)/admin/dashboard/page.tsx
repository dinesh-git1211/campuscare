import Link from "next/link";
import { authLinkClass } from "@/components/auth-card";
import { DashboardPlaceholder } from "@/components/dashboard-placeholder";
import { Card, CardContent, CardHeader } from "@/components/ui/card";

export default function Page() {
  return (
    <div className="space-y-4">
      <DashboardPlaceholder />
      <Card>
        <CardHeader>
          <h2 className="text-lg font-semibold">Manage</h2>
        </CardHeader>
        <CardContent className="flex flex-col">
          <Link href="/admin/staff" className={authLinkClass}>
            Staff accounts
          </Link>
          <Link href="/admin/departments" className={authLinkClass}>
            Departments
          </Link>
        </CardContent>
      </Card>
    </div>
  );
}
