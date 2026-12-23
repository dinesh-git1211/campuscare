import { describe, expect, it } from "vitest";
import { isProtectedPath, landingPath, signOutPath } from "./routes";

describe("landingPath", () => {
    it("maps each role to its dashboard", () => {
        expect(landingPath("student")).toBe("/student/dashboard");
        expect(landingPath("staff")).toBe("/staff/dashboard");
        expect(landingPath("university_admin")).toBe("/admin/dashboard");
    });
    it("sends unknown roles to /unauthorized", () => {
        expect(landingPath("platform_admin")).toBe("/unauthorized");
        expect(landingPath("")).toBe("/unauthorized");
    });
});

describe("isProtectedPath", () => {
    it("protects portal, profile and change-password paths", () => {
        for (const p of ["/student/dashboard", "/staff", "/admin/complaints/1", "/profile", "/change-password"]) {
            expect(isProtectedPath(p)).toBe(true);
        }
    });
    it("leaves public paths alone", () => {
        for (const p of ["/", "/login", "/register", "/reset-password", "/auth/callback", "/unauthorized", "/studentx"]) {
            expect(isProtectedPath(p)).toBe(false);
        }
    });
});

describe("signOutPath", () => {
    it("includes the reason", () => {
        expect(signOutPath("inactive")).toBe("/auth/signout?reason=inactive");
        expect(signOutPath("expired")).toBe("/auth/signout?reason=expired");
    });
});