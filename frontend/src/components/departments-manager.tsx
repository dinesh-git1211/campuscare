"use client";

import { useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import type { Department } from "@/lib/admin-types";
import { apiCall } from "@/lib/api-client";

type Mode = "view" | "edit" | "confirm-off";

function DepartmentCard({ dept, onSaved }: { dept: Department; onSaved: (d: Department) => void }) {
  const [mode, setMode] = useState<Mode>("view");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState("");
  const editButton = useRef<HTMLButtonElement>(null);

  async function save(body: { description?: string; is_active?: boolean }, message: string) {
    setBusy(true);
    setError(null);
    setSaved("");
    const r = await apiCall<Department>(`/api/departments/${dept.id}`, { method: "PATCH", body: JSON.stringify(body) });
    if (!r.ok) {
      setBusy(false);
      return setError(r.message);
    }
    onSaved(r.data);
    flushSync(() => { // update the page first: a disabled button cannot take focus
      setBusy(false);
      setMode("view");
      setSaved(message);
    });
    editButton.current?.focus(); // the form or warning just closed; keep keyboard users in place
  }

  function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    void save({ description: String(new FormData(e.currentTarget).get("description") ?? "").trim() }, "Description saved.");
  }

  const descId = `desc-${dept.id}`;
  return (
    <div className="flex h-full flex-col gap-4 rounded-xl bg-card py-4 text-sm text-card-foreground ring-1 ring-foreground/10">
      <div className="grid gap-2 px-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold">{dept.name}</h2>
          <span
            className={`rounded-md px-2 py-0.5 text-xs font-medium ${
              dept.is_active ? "bg-secondary text-secondary-foreground" : "border border-destructive text-destructive"
            }`}
          >
            {dept.is_active ? "Active" : "Inactive"}
          </span>
        </div>
        <p className="text-sm text-muted-foreground">{dept.staff_count} active staff</p>
      </div>
      <div className="flex flex-1 flex-col gap-3 px-4">
        <p className="break-words text-sm">{dept.description || "No description yet."}</p>

        {mode === "edit" && (
          <form onSubmit={onSubmit} className="space-y-3">
            <div className="space-y-1.5">
              <Label htmlFor={descId}>Description</Label>
              <textarea
                id={descId}
                name="description"
                defaultValue={dept.description ?? ""}
                maxLength={500}
                rows={4}
                aria-describedby={`${descId}-hint`}
                className="w-full rounded-lg border border-input bg-transparent px-2.5 py-2 text-base outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 md:text-sm"
              />
              <p id={`${descId}-hint`} className="text-sm text-muted-foreground">
                Up to 500 characters. Leave empty to clear it.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" className="h-11" disabled={busy} aria-busy={busy}>
                {busy ? "Saving…" : "Save"}
              </Button>
              <Button type="button" variant="outline" className="h-11" disabled={busy} onClick={() => setMode("view")}>
                Cancel
              </Button>
            </div>
          </form>
        )}

        {mode === "confirm-off" && (
          <div role="group" aria-label={`Confirm deactivating ${dept.name}`} className="space-y-3 rounded-lg border border-destructive/40 p-3">
            <p className="text-sm">
              While inactive, this category cannot be confirmed on complaints and no staff can be added to it. Existing complaints and
              staff are unchanged.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="destructive"
                className="h-11"
                disabled={busy}
                aria-busy={busy}
                onClick={() => save({ is_active: false }, "Department deactivated.")}
              >
                {busy ? "Saving…" : "Yes, deactivate"}
              </Button>
              <Button type="button" variant="outline" className="h-11" disabled={busy} onClick={() => setMode("view")}>
                Cancel
              </Button>
            </div>
          </div>
        )}

        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        <p role="status" className="min-h-5 text-sm text-muted-foreground">
          {saved}
        </p>

        <div className="mt-auto flex flex-wrap gap-2">
          <Button
            ref={editButton}
            type="button"
            variant="outline"
            className="h-11"
            aria-expanded={mode === "edit"}
            disabled={busy}
            onClick={() => setMode(mode === "edit" ? "view" : "edit")}
          >
            Edit description
          </Button>
          {dept.is_active ? (
            <Button type="button" variant="outline" className="h-11" disabled={busy} onClick={() => setMode("confirm-off")}>
              Deactivate
            </Button>
          ) : (
            <Button type="button" className="h-11" disabled={busy} aria-busy={busy} onClick={() => save({ is_active: true }, "Department activated.")}>
              {busy ? "Saving…" : "Activate"}
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}

export function DepartmentsManager({ initial }: { initial: Department[] }) {
  const [list, setList] = useState(initial);
  if (list.length === 0) return <p className="text-sm">No departments found.</p>;
  return (
    <ul className="grid gap-4 md:grid-cols-2">
      {list.map((d) => (
        <li key={d.id}>
          <DepartmentCard dept={d} onSaved={(n) => setList((l) => l.map((x) => (x.id === n.id ? n : x)))} />
        </li>
      ))}
    </ul>
  );
}
