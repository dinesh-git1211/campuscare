import { redirect } from "next/navigation";
import { requireMe } from "@/lib/me";
import { landingPath } from "@/lib/routes";

// "/" has no content: it only sends each visitor to the right place.
// requireMe() handles no session, 401/403 and must_change_password; this adds the role landing page.
export default async function Home() {
  const me = await requireMe();
  redirect(landingPath(me.role));
}
