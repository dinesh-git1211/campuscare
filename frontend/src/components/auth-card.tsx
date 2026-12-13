import { Card, CardContent, CardDescription, CardHeader } from "@/components/ui/card";

// Shared look for every auth page: centred card, one <h1>, 44px-high links.
export const authLinkClass = "inline-flex min-h-11 items-center text-primary underline underline-offset-4";

export function AuthCard({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <main className="flex min-h-dvh items-center justify-center bg-muted/40 p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="space-y-1.5">
          <p className="text-sm font-semibold text-primary">CampusCare</p>
          <h1 className="text-2xl font-semibold leading-tight">{title}</h1>
          {description && <CardDescription>{description}</CardDescription>}
        </CardHeader>
        <CardContent>{children}</CardContent>
      </Card>
    </main>
  );
}
