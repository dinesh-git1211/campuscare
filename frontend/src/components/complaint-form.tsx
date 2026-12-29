"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Field } from "@/components/field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { apiCall } from "@/lib/api-client";
import { BUILDINGS, PHOTO_ACCEPT, photoError } from "@/lib/complaints";

const boxClass =
  "w-full rounded-lg border border-input bg-transparent px-2.5 text-base outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 md:text-sm dark:bg-input/30";

export function ComplaintForm() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fileError, setFileError] = useState<string>();

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    if (!String(data.get("description")).trim()) return setError("Describe the problem.");
    const image = data.get("image");
    if (image instanceof File) {
      if (!image.name) data.delete("image"); // no photo chosen
      else if (photoError(image)) return setFileError(photoError(image)!);
    }
    setBusy(true);
    setError(null);
    const r = await apiCall<{ id: string }>("/api/complaints", { method: "POST", body: data });
    if (!r.ok) {
      setBusy(false);
      return setError(r.message);
    }
    router.push(`/student/complaints/${r.data.id}`); // stays busy so the report cannot be sent twice
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <Field id="title" label="Title" maxLength={150} pattern=".*\S.*" hint="For example: Ceiling fan not working" required />
      <div className="space-y-1.5">
        <Label htmlFor="description">Description</Label>
        <textarea
          id="description"
          name="description"
          maxLength={2000}
          rows={5}
          aria-describedby="description-hint"
          className={`${boxClass} py-2`}
          required
        />
        <p id="description-hint" className="text-sm text-muted-foreground">
          What is wrong, and since when? Mention sparks, smoke or water leaks if you see any.
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor="building">Building</Label>
          <select id="building" name="building" defaultValue="" required className={`${boxClass} h-11`}>
            <option value="" disabled>
              Choose a building
            </option>
            {BUILDINGS.map((b) => (
              <option key={b}>{b}</option>
            ))}
          </select>
        </div>
        <Field id="room_detail" label="Room or exact spot" maxLength={100} pattern=".*\S.*" hint="For example: Room 204" required />
      </div>
      <Field
        id="image"
        label="Photo (optional)"
        type="file"
        accept={PHOTO_ACCEPT}
        hint="JPG, PNG or WEBP, up to 5 MB."
        error={fileError}
        onChange={(e) => {
          const file = e.target.files?.[0];
          setFileError(file ? (photoError(file) ?? undefined) : undefined);
        }}
      />
      {error && (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      <Button type="submit" className="h-11 w-full sm:w-auto" disabled={busy} aria-busy={busy}>
        {busy ? "Sending…" : "Submit complaint"}
      </Button>
    </form>
  );
}
