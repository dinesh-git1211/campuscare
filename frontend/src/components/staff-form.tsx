"use client";

import { useState } from "react";
import { Field } from "@/components/field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import type { Department, Staff } from "@/lib/admin-types";

export type StaffValues = { full_name: string; email: string; department_id: string; staff_code: string };

const selectClass =
  "h-11 w-full rounded-lg border border-input bg-transparent px-2.5 text-base outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 md:text-sm dark:bg-input/30";
const domain = process.env.NEXT_PUBLIC_EMAIL_DOMAIN; // UI hint only: the backend checks the real domain

// Add form (no `staff`) or edit form (`staff` given). onSubmit returns an error message, or null on success.
export function StaffForm({
  staff,
  departments,
  onSubmit,
  onCancel,
}: {
  staff?: Staff;
  departments: Department[];
  onSubmit: (v: StaffValues) => Promise<string | null>;
  onCancel: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const get = (k: string) => String(f.get(k) ?? "").trim();
    setBusy(true);
    setError(null);
    const message = await onSubmit({
      full_name: get("full_name"),
      email: get("email").toLowerCase(),
      department_id: get("department_id"),
      staff_code: get("staff_code"),
    });
    setBusy(false);
    if (message) setError(message);
  }

  return (
    <form onSubmit={submit} className="max-w-xl space-y-4">
      <Field id="full_name" label="Full name" defaultValue={staff?.full_name} maxLength={120} pattern=".*\S.*" autoComplete="off" required />
      {staff ? (
        <p className="text-sm text-muted-foreground">
          Email: <span className="break-all">{staff.email}</span> (cannot be changed)
        </p>
      ) : (
        <Field
          id="email"
          label="Email"
          type="email"
          maxLength={150}
          autoComplete="off"
          hint={domain ? `Must end with @${domain}` : undefined}
          required
        />
      )}
      <div className="space-y-1.5">
        <Label htmlFor="department_id">Department</Label>
        <select id="department_id" name="department_id" defaultValue={staff?.department_id ?? ""} required className={selectClass}>
          {!staff && (
            <option value="" disabled>
              Choose a department
            </option>
          )}
          {departments.map((d) => (
            <option key={d.id} value={d.id} disabled={!d.is_active && d.id !== staff?.department_id}>
              {d.name}
              {d.is_active ? "" : " (inactive)"}
            </option>
          ))}
        </select>
      </div>
      <Field id="staff_code" label="Staff code" defaultValue={staff?.staff_code} maxLength={50} pattern=".*\S.*" autoComplete="off" hint="Must be unique." required />
      {error && (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" className="h-11" disabled={busy} aria-busy={busy}>
          {busy ? "Saving…" : staff ? "Save changes" : "Create staff account"}
        </Button>
        <Button type="button" variant="outline" className="h-11" disabled={busy} onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
