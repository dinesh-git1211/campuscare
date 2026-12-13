"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { createClient } from "@/lib/supabase/client";

export function SignOutButton() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);

  async function onClick() {
    setLoading(true);
    await createClient().auth.signOut();
    router.replace("/login");
    router.refresh(); // drop any cached signed-in pages
  }

  return (
    <Button type="button" variant="outline" className="h-11" onClick={onClick} disabled={loading} aria-busy={loading}>
      {loading ? "Signing out…" : "Sign out"}
    </Button>
  );
}
