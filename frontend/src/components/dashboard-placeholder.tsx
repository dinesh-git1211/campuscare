import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { requireMe } from "@/lib/me";
import { roleLabel } from "@/lib/role-label";

// Same placeholder for all three portals until the real dashboards are built.
export async function DashboardPlaceholder() {
  const me = await requireMe(); // cached: no extra API call
  return (
    <Card>
      <CardHeader className="space-y-1.5">
        <h1 className="text-2xl font-semibold leading-tight">Welcome, {me.full_name}</h1>
        <p className="text-sm text-muted-foreground">Signed in as {roleLabel(me.role)}</p>
      </CardHeader>
      <CardContent>
        <p className="text-sm">Your dashboard is coming in a later milestone.</p>
      </CardContent>
    </Card>
  );
}
