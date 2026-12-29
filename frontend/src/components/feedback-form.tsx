"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { apiCall } from "@/lib/api-client";

export function FeedbackForm({ complaintId }: { complaintId: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    setBusy(true);
    setError(null);
    const r = await apiCall(`/api/complaints/${complaintId}/feedback`, {
      method: "POST",
      body: JSON.stringify({ rating: Number(data.get("rating")), comment: String(data.get("comment")).trim() || null }),
    });
    if (!r.ok) {
      setBusy(false);
      return setError(r.message);
    }
    router.refresh(); // the page reloads its data and shows the saved rating instead of this form
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <fieldset>
        <legend className="text-sm font-medium">Your rating (1 = poor, 5 = excellent)</legend>
        <div className="flex flex-wrap gap-2">
          {[1, 2, 3, 4, 5].map((n) => (
            <label key={n} className="flex min-h-11 min-w-11 items-center justify-center gap-1.5 text-sm">
              <input type="radio" name="rating" value={n} className="size-4" required />
              {n}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="space-y-1.5">
        <Label htmlFor="comment">Comment (optional)</Label>
        <textarea
          id="comment"
          name="comment"
          maxLength={1000}
          rows={3}
          className="w-full rounded-lg border border-input bg-transparent px-2.5 py-2 text-base outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 md:text-sm dark:bg-input/30"
        />
      </div>
      {error && (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      <Button type="submit" className="h-11" disabled={busy} aria-busy={busy}>
        {busy ? "Sending…" : "Send feedback"}
      </Button>
    </form>
  );
}
