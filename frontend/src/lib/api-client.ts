import { errorMessage } from "./admin-forms";
import { apiFetch } from "./api";
import { signOutPath } from "./routes";
import { createClient } from "./supabase/client";

export type ApiResult<T> = { ok: true; data: T } | { ok: false; message: string };

// Browser calls (mutations): the token comes from the Supabase cookie session and is never stored or logged.
export async function apiCall<T>(path: string, init: RequestInit = {}): Promise<ApiResult<T>> {
    const {
        data: { session },
    } = await createClient().auth.getSession();
    if (!session) {
        window.location.assign(signOutPath("expired"));
        return { ok: false, message: "Your session expired. Please sign in again." };
    }
    try {
        const res = await apiFetch(path, session.access_token, init);
        const body = await res.json().catch(() => null); // 401 is handled inside apiFetch
        return res.ok ? { ok: true, data: body as T } : { ok: false, message: errorMessage(res.status, body?.detail) };
    } catch {
        return { ok: false, message: "Could not reach the server. Please try again." };
    }
}
