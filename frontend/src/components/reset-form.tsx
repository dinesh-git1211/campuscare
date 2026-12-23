"use client";

import Link from "next/link";
import { useState } from "react";
import { AuthCard, authLinkClass } from "@/components/auth-card";
import { Field } from "@/components/field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { createClient } from "@/lib/supabase/client";

export function ResetForm() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const email = String(new FormData(e.currentTarget).get("email") ?? "").trim().toLowerCase();
    setLoading(true);
    setError(null);
    const { error } = await createClient().auth.resetPasswordForEmail(email, {
      redirectTo: `${process.env.NEXT_PUBLIC_SITE_URL}/auth/callback?next=/change-password`,
    });
    setLoading(false);
    if (error) {
      setError(
        error.status === 429
          ? "Too many requests. Please wait a few minutes and try again."
          : "Could not send the email. Please try again.",
      );
      return;
    }
    setSentTo(email); // Supabase reports success for unknown emails too, so nothing is revealed
  }

  if (sentTo) {
    return (
      <AuthCard title="Check your email" description={`If an account exists for ${sentTo}, we sent a link to reset the password.`}>
        <div role="status" className="space-y-2 text-sm">
          <p>Open the link in this same browser. If you do not see it, check your spam folder.</p>
          <Link href="/login" className={authLinkClass}>
            Back to sign in
          </Link>
        </div>
      </AuthCard>
    );
  }

  return (
    <AuthCard title="Reset your password" description="Enter your email and we will send you a reset link.">
      <form onSubmit={onSubmit} className="space-y-4">
        <Field id="email" label="Email" type="email" autoComplete="email" required />
        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        <Button type="submit" className="h-11 w-full" disabled={loading} aria-busy={loading}>
          {loading ? "Sending…" : "Send reset link"}
        </Button>
        <div className="flex justify-center text-sm">
          <Link href="/login" className={authLinkClass}>
            Back to sign in
          </Link>
        </div>
      </form>
    </AuthCard>
  );
}
