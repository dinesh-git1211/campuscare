import { NextResponse, type NextRequest } from "next/server";
import { createClient } from "@/lib/supabase/server";

// Server pages cannot clear cookies, so they redirect here. Also safe to call with no session.
export async function GET(request: NextRequest) {
  const { searchParams, origin } = request.nextUrl;
  const base = process.env.NEXT_PUBLIC_SITE_URL ?? origin;
  const reason = searchParams.get("reason");

  const supabase = await createClient();
  await supabase.auth.signOut();

  const known = reason === "inactive" || reason === "expired";
  return NextResponse.redirect(new URL(known ? `/login?error=${reason}` : "/login", base));
}
