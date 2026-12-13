import { describe, expect, it } from "vitest";
import { guardDecision, type MeResult } from "./guard";

const ok = (role: string, mustChange = false): MeResult => ({
    kind: "ok",
    me: {
        id: "1",
        institution_id: "i1",
        full_name: "Test",
        email: "t@uni.edu",
        role,
        is_active: true,
        is_verified: true,
        must_change_password: mustChange,
    },
});

describe("guardDecision", () => {
    it("no session -> /login", () => {
        expect(guardDecision({ kind: "no_session" })).toEqual({ action: "redirect", to: "/login" });
    });
    it("API 401 -> sign out (expired)", () => {
        expect(guardDecision({ kind: "unauthenticated" })).toEqual({
            action: "redirect",
            to: "/auth/signout?reason=expired",
        });
    });
    it("API 403 -> sign out (inactive)", () => {
        expect(guardDecision({ kind: "forbidden" })).toEqual({
            action: "redirect",
            to: "/auth/signout?reason=inactive",
        });
    });
    it("API down -> error, never a redirect loop", () => {
        expect(guardDecision({ kind: "error" })).toEqual({ action: "error" });
    });
    it("must_change_password comes before any dashboard", () => {
        expect(guardDecision(ok("university_admin", true), { requiredRole: "university_admin" })).toEqual({
            action: "redirect",
            to: "/change-password",
        });
    });
    it("change-password page itself is allowed when the flag is set", () => {
        expect(guardDecision(ok("staff", true), { allowMustChange: true })).toEqual({ action: "allow" });
    });
    it("wrong role -> /unauthorized", () => {
        expect(guardDecision(ok("student"), { requiredRole: "university_admin" })).toEqual({
            action: "redirect",
            to: "/unauthorized",
        });
    });
    it("right role -> allow", () => {
        expect(guardDecision(ok("staff"), { requiredRole: "staff" })).toEqual({ action: "allow" });
    });
    it("no role required -> allow any signed-in user", () => {
        expect(guardDecision(ok("student"))).toEqual({ action: "allow" });
    });
});