import { CHANGE_PASSWORD_PATH, LOGIN_PATH, UNAUTHORIZED_PATH, signOutPath, type Role } from "./routes";

// Shape of GET /api/auth/me
export type Me = {
    id: string;
    institution_id: string;
    full_name: string;
    email: string;
    role: string;
    is_active: boolean;
    is_verified: boolean;
    must_change_password: boolean;
};

export type MeResult =
    | { kind: "ok"; me: Me }
    | { kind: "no_session" } // no signed-in Supabase user
    | { kind: "unauthenticated" } // API said 401
    | { kind: "forbidden" } // API said 403 (inactive / unverified / no profile)
    | { kind: "error" }; // API down or 5xx

export type Decision =
    | { action: "allow" }
    | { action: "redirect"; to: string }
    | { action: "error" };

type Options = { requiredRole?: Role; allowMustChange?: boolean };

// Pure rules: given what /me said, where should this page send the user?
export function guardDecision(result: MeResult, opts: Options = {}): Decision {
    switch (result.kind) {
        case "no_session":
            return { action: "redirect", to: LOGIN_PATH };
        case "unauthenticated":
            return { action: "redirect", to: signOutPath("expired") };
        case "forbidden":
            return { action: "redirect", to: signOutPath("inactive") };
        case "error":
            return { action: "error" };
    }
    // result.kind === "ok"
    if (result.me.must_change_password && !opts.allowMustChange) {
        return { action: "redirect", to: CHANGE_PASSWORD_PATH };
    }
    if (opts.requiredRole && result.me.role !== opts.requiredRole) {
        return { action: "redirect", to: UNAUTHORIZED_PATH };
    }
    return { action: "allow" };
}