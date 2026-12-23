import { cache } from "react";
import { redirect } from "next/navigation";
import { apiFetch } from "./api";
import { guardDecision, type Me, type MeResult } from "./guard";
import type { Role } from "./routes";
import { createClient } from "./supabase/server";

// Server-side only. cache() = one /me call per request, shared by layout and page.
export const getMe = cache(async (): Promise<MeResult> => {
    const supabase = await createClient();
    const {
        data: { user },
    } = await supabase.auth.getUser(); // validated with Supabase, not just read from the cookie
    if (!user) return { kind: "no_session" };

    const {
        data: { session },
    } = await supabase.auth.getSession(); // only used to get the access token
    if (!session) return { kind: "no_session" };

    try {
        const res = await apiFetch("/api/auth/me", session.access_token);
        if (res.status === 401) return { kind: "unauthenticated" };
        if (res.status === 403) return { kind: "forbidden" };
        if (!res.ok) return { kind: "error" };
        return { kind: "ok", me: (await res.json()) as Me };
    } catch {
        return { kind: "error" };
    }
});

// Call at the top of a layout/page: redirects when not allowed, otherwise returns the trusted user.
export async function requireMe(opts: { requiredRole?: Role; allowMustChange?: boolean } = {}): Promise<Me> {
    const result = await getMe();
    const decision = guardDecision(result, opts);
    if (decision.action === "redirect") redirect(decision.to);
    if (decision.action === "error" || result.kind !== "ok") {
        throw new Error("Could not reach the CampusCare API. Is the backend running?");
    }
    return result.me;
}