import Link from "next/link";
import { SignOutButton } from "@/components/sign-out-button";
import { requireMe } from "@/lib/me";
import { landingPath } from "@/lib/routes";

const navLink = "inline-flex min-h-11 items-center px-2 text-sm underline-offset-4 hover:underline";

// Every signed-in page lives here. requireMe() enforces: session, active/verified, and the
// must_change_password rule (redirects to /change-password). Role checks are in each portal layout.
export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const me = await requireMe();
  return (
    <div className="min-h-dvh bg-muted/40">
      <header className="border-b bg-background">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-x-4 px-4">
          <span className="py-3 font-semibold">CampusCare</span>
          <nav aria-label="Main" className="flex flex-wrap items-center gap-x-2 py-1">
            <Link href={landingPath(me.role)} className={navLink}>
              Dashboard
            </Link>
            <Link href="/profile" className={navLink}>
              Profile
            </Link>
            <SignOutButton />
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-5xl p-4">{children}</main>
    </div>
  );
}
