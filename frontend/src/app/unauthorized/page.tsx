import Link from "next/link";
import { AuthCard, authLinkClass } from "@/components/auth-card";

export default function UnauthorizedPage() {
  return (
    <AuthCard title="Access denied" description="Your account does not have access to that page.">
      {/* "/" sends the user to their own dashboard (or to /login if signed out) */}
      <Link href="/" className={authLinkClass}>
        Go to my dashboard
      </Link>
    </AuthCard>
  );
}
