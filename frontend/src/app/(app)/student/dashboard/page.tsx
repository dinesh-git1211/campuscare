import Link from "next/link";
import { authLinkClass } from "@/components/auth-card";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { requireMe } from "@/lib/me";

export default async function Page() {
  const me = await requireMe(); // cached: no extra API call
  return (
    <Card>
      <CardHeader>
        <h1 className="text-2xl font-semibold leading-tight">Welcome, {me.full_name}</h1>
        <p className="text-sm text-muted-foreground">Report a campus problem and follow its progress.</p>
      </CardHeader>
      <CardContent className="flex flex-col">
        <Link href="/student/complaints/new" className={authLinkClass}>
          Report a problem
        </Link>
        <Link href="/student/complaints" className={authLinkClass}>
          My complaints
        </Link>
      </CardContent>
    </Card>
  );
}
