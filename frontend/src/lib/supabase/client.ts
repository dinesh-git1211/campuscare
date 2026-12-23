import { createBrowserClient } from "@supabase/ssr";

// Browser client: Auth only (anon key). Application data never goes through Supabase from the browser.
export function createClient() {
    return createBrowserClient(
        process.env.NEXT_PUBLIC_SUPABASE_URL!,
        process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    );
}