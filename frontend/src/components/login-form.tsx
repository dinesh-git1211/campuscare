"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { AuthCard, authLinkClass } from "@/components/auth-card";
import { Field } from "@/components/field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { createClient } from "@/lib/supabase/client";

// Wrong password and unknown email deliberately get the same message.
function loginError(error: { code?: string; status?: number }) {
  if (error.code === "email_not_confirmed") return "Please confirm your email first. Check your inbox for the link.";
  if (error.code === "user_banned") return "This account is inactive. Contact your university admin.";
  if (error.status === 429) return "Too many attempts. Please wait a few minutes and try again.";
  if (error.status === 400) return "Incorrect email or password.";
  return "Could not sign in. Please try again.";
}

export function LoginForm({ notice }: { notice?: string }) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setLoading(true);
    setError(null);
    const { error } = await createClient().auth.signInWithPassword({
      email: String(f.get("email") ?? "").trim().toLowerCase(),
      password: String(f.get("password") ?? ""),
    });
    if (error) {
      setError(loginError(error));
      setLoading(false);
      return;
    }
    // "/" decides the landing page from the trusted role; refresh() makes the server see the new cookie.
    router.replace("/");
    router.refresh();
  }

  return (
    <AuthCard title="Sign in" description="Use your CampusCare account.">
      <form onSubmit={onSubmit} className="space-y-4">
        {notice && (
          <Alert>
            <AlertDescription>{notice}</AlertDescription>
          </Alert>
        )}
        <Field id="email" label="Email" type="email" autoComplete="email" required />
        <Field id="password" label="Password" type="password" autoComplete="current-password" required />
        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        <Button type="submit" className="h-11 w-full" disabled={loading} aria-busy={loading}>
          {loading ? "Signing in…" : "Sign in"}
        </Button>
        <div className="flex flex-col items-center text-sm">
          <Link href="/reset-password" className={authLinkClass}>
            Forgot password?
          </Link>
          <Link href="/register" className={authLinkClass}>
            Student? Create an account
          </Link>
        </div>
      </form>
    </AuthCard>
  );
}
