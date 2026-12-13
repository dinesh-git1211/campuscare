export type Role = "student" | "staff" | "university_admin";

export const LOGIN_PATH = "/login";
export const CHANGE_PASSWORD_PATH = "/change-password";
export const UNAUTHORIZED_PATH = "/unauthorized";

// Where each role lands after login. Unknown role -> /unauthorized (fail closed).
export function landingPath(role: string): string {
    switch (role) {
        case "student":
            return "/student/dashboard";
        case "staff":
            return "/staff/dashboard";
        case "university_admin":
            return "/admin/dashboard";
        default:
            return UNAUTHORIZED_PATH;
    }
}

const PROTECTED_PREFIXES = ["/student", "/staff", "/admin", "/profile", "/change-password"];

// Used by middleware: these paths need a session cookie.
export function isProtectedPath(pathname: string): boolean {
    return PROTECTED_PREFIXES.some((p) => pathname === p || pathname.startsWith(p + "/"));
}

export type SignOutReason = "inactive" | "expired";

// Server code cannot clear cookies, so it redirects here and the route handler signs out.
export function signOutPath(reason: SignOutReason): string {
    return `/auth/signout?reason=${reason}`;
}