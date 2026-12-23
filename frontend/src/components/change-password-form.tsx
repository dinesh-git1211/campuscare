"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Field } from "@/components/field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import { signOutPath } from "@/lib/routes";
import { createClient } from "@/lib/supabase/client";

export function ChangePasswordForm({ landing }: { landing: string }) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmError, setConfirmError] = useState<string>();

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const password = String(f.get("new_password") ?? "");
    if (password !== String(f.get("confirm_password") ?? "")) {
      setConfirmError("Passwords do not match.");
      return;
    }
    setConfirmError(undefined);
    setError(null);
    setLoading(true);

    const {
      data: { session },
    } = await createClient().auth.getSession();
    if (!session) {
      window.location.assign(signOutPath("expired"));
      return;
    }

    try {
      const res = await apiFetch("/api/auth/change-password", session.access_token, {
        method: "POST",
        body: JSON.stringify({ new_password: password }),
      });
      if (res.ok) {
        router.replace(landing); // the server layout re-checks /me, which now says must_change_password = false
        router.refresh();
        return;
      }
      if (res.status === 401) return; // apiFetch is already signing the user out
      if (res.status === 403) {
        window.location.assign(signOutPath("inactive"));
        return;
      }
      setError(
        res.status === 400
          ? "That password was not accepted. Choose a different, stronger password (not your current one)."
          : res.status === 422
            ? "Use 8 to 72 characters."
            : "Could not change the password. Please try again.",
      );
    } catch {
      setError("Could not reach the server. Please try again.");
    }
    setLoading(false);
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <Field
        id="new_password"
        label="New password"
        type="password"
        autoComplete="new-password"
        minLength={8}
        maxLength={72}
        hint="8 to 72 characters."
        required
      />
      <Field
        id="confirm_password"
        label="Confirm new password"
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
        {loading ? "Saving…" : "Save password"}
      </Button>
    </form>
  );
}
