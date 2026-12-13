import { LoginForm } from "@/components/login-form";

// Messages for /login?error=... (set by /auth/signout and /auth/callback).
const NOTICES = new Map([
  ["inactive", "Your account is inactive or not verified. Verify your email or contact your university admin."],
  ["expired", "Your session expired. Please sign in again."],
  [
    "callback",
    "That link could not be completed in this browser. If you were confirming your email, it may already be confirmed, so try signing in. For a password reset, request a new link and open it in the same browser.",
  ],
]);

export default async function LoginPage({ searchParams }: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  return <LoginForm notice={error ? NOTICES.get(error) : undefined} />;
}
