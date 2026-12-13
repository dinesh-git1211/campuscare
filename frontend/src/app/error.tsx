"use client";

import { AuthCard } from "@/components/auth-card";
import { Button } from "@/components/ui/button";

// Shown when a page throws, most often because the FastAPI backend is not running.
export default function Error({ reset }: { error: Error; reset: () => void }) {
  return (
    <AuthCard title="Something went wrong" description="We could not load this page. Please check the server is running and try again.">
      <Button type="button" className="h-11 w-full" onClick={reset}>
        Try again
      </Button>
    </AuthCard>
  );
}
