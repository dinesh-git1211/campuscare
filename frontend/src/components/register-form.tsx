"use client";

import Link from "next/link";
import { useState } from "react";
import { AuthCard, authLinkClass } from "@/components/auth-card";
import { Field } from "@/components/field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { createClient } from "@/lib/supabase/client";

// UI hint only: the database signup trigger is the real domain check.
const domain = process.env.NEXT_PUBLIC_EMAIL_DOMAIN;

function signUpError(error: { code?: string; message: string; status?: number }) {
  // The trigger raises this when the domain is wrong or the enrollment number is taken.
  if (error.message.includes("Database error saving new user"))
    return "We could not create your account. Check that you used your university email and that your enrollment number is not already registered.";
  if (error.code === "weak_password") return "That password is too weak. Use at least 8 characters with letters and numbers.";
  if (error.code === "over_email_send_rate_limit" || error.status === 429)
    return "Too many requests. Please wait a few minutes and try again.";
  return "Could not create your account. Please try again.";
}

export function RegisterForm() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmError, setConfirmError] = useState<string>();
  const [sentTo, setSentTo] = useState<string | null>(null);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const get = (k: string) => String(f.get(k) ?? "").trim();
    const password = String(f.get("password") ?? "");
    if (password !== String(f.get("confirm_password") ?? "")) {
      setConfirmError("Passwords do not match.");
      return;
    }
    setConfirmError(undefined);
    setError(null);
    setLoading(true);
    const email = get("email").toLowerCase();
    const semester = get("semester");
    const { error } = await createClient().auth.signUp({
      email,
      password,
      options: {
        emailRedirectTo: `${process.env.NEXT_PUBLIC_SITE_URL}/auth/callback`,
        data: {
          full_name: get("full_name"),
          enrollment_number: get("enrollment_number"),
          programme: get("programme"),
          ...(semester ? { semester: Number(semester) } : {}),
        },
      },
    });
    setLoading(false);
    if (error) {
      setError(signUpError(error));
      return;
    }
    setSentTo(email); // no session exists until the email link is opened
  }

  if (sentTo) {
    return (
      <AuthCard title="Check your email" description={`We sent a confirmation link to ${sentTo}.`}>
        <div role="status" className="space-y-2 text-sm">
          <p>Open the link in this same browser, then sign in. If you do not see it, check your spam folder.</p>
          <Link href="/login" className={authLinkClass}>
            Back to sign in
          </Link>
        </div>
      </AuthCard>
    );
  }

  return (
    <AuthCard title="Create your account" description="For students. Staff and admins receive their accounts from the university.">
      <form onSubmit={onSubmit} className="space-y-4">
        <Field id="full_name" label="Full name" autoComplete="name" required />
        <Field
          id="email"
          label="University email"
          type="email"
          autoComplete="email"
          hint={domain ? `Must end with @${domain}` : undefined}
          required
        />
        <Field id="enrollment_number" label="Enrollment number" autoComplete="off" required />
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="programme" label="Programme" placeholder="e.g. BCA" required />
          <Field id="semester" label="Semester (optional)" type="number" inputMode="numeric" min={1} max={12} />
        </div>
        <Field
          id="password"
          label="Password"
          type="password"
          autoComplete="new-password"
          minLength={8}
          maxLength={72}
          hint="At least 8 characters."
          required
        />
        <Field
          id="confirm_password"
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          error={confirmError}
          required
        />
        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        <Button type="submit" className="h-11 w-full" disabled={loading} aria-busy={loading}>
          {loading ? "Creating account…" : "Create account"}
        </Button>
        <p className="text-center text-sm text-muted-foreground">
          Already registered?{" "}
          <Link href="/login" className={authLinkClass}>
            Sign in
          </Link>
        </p>
      </form>
    </AuthCard>
  );
}
