import { signOutPath } from "./routes";

// Every call to FastAPI goes through here. The token is passed in, never stored or logged.
export async function apiFetch(path: string, token: string, init: RequestInit = {}): Promise<Response> {
    const headers = new Headers(init.headers);
    headers.set("Authorization", `Bearer ${token}`);
    // FormData must keep the browser's own multipart Content-Type (it carries the boundary).
    if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");

    const res = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}${path}`, {
        ...init,
        headers,
        cache: "no-store",
    });

    // In the browser a 401 means the session is dead: sign out. On the server, getMe() handles 401.
    if (res.status === 401 && typeof window !== "undefined") {
        window.location.assign(signOutPath("expired"));
    }
    return res;
}
