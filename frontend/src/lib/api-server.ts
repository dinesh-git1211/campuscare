import { notFound, redirect } from "next/navigation";
import { apiFetch } from "./api";
import { LOGIN_PATH } from "./routes";
import { createClient } from "./supabase/server";

// Server pages: GET JSON from FastAPI with the validated session token. A failure shows app/error.tsx.
export async function serverGet<T>(path: string): Promise<T> {
    const supabase = await createClient();
    const {
        data: { user },
    } = await supabase.auth.getUser(); // validated with Supabase, not just read from the cookie
    const {
        data: { session },
    } = await supabase.auth.getSession(); // only used to get the access token
    if (!user || !session) redirect(LOGIN_PATH);

    const res = await apiFetch(path, session.access_token);
    if (res.status === 404 || res.status === 422) notFound(); // unknown or malformed id in the URL
    if (!res.ok) throw new Error(`The CampusCare API answered ${res.status} for ${path}.`);
    return (await res.json()) as T;
}
