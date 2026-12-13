import Link from "next/link";
import { authLinkClass } from "@/components/auth-card";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { requireMe } from "@/lib/me";
import { roleLabel } from "@/lib/role-label";

export default async function ProfilePage() {
  const me = await requireMe();
  return (
    <Card className="max-w-xl">
      <CardHeader>
        <h1 className="text-2xl font-semibold leading-tight">Your profile</h1>
      </CardHeader>
      <CardContent className="space-y-4">
        <dl className="grid grid-cols-[7rem_1fr] gap-y-2 text-sm">
          <dt className="text-muted-foreground">Name</dt>
          <dd>{me.full_name}</dd>
          <dt className="text-muted-foreground">Email</dt>
          <dd className="break-all">{me.email}</dd>
          <dt className="text-muted-foreground">Role</dt>
          <dd>{roleLabel(me.role)}</dd>
        </dl>
        <Link href="/change-password" className={authLinkClass}>
          Change password
        </Link>
      </CardContent>
    </Card>
  );
}
