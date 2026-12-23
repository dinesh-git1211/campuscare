import { describe, expect, it } from "vitest";
import { safeNext } from "./safe-next";

describe("safeNext", () => {
    it("keeps internal paths", () => {
        expect(safeNext("/change-password")).toBe("/change-password");
        expect(safeNext("/student/dashboard?x=1")).toBe("/student/dashboard?x=1");
    });
    it("falls back for empty values", () => {
        expect(safeNext(null)).toBe("/");
        expect(safeNext(undefined)).toBe("/");
        expect(safeNext("")).toBe("/");
    });
    it("blocks external and tricky URLs", () => {
        for (const bad of [
            "https://evil.com",
            "//evil.com",
            "/\\evil.com",
            "javascript:alert(1)",
            "evil.com",
            "/ok\n/evil",
        ]) {
            expect(safeNext(bad)).toBe("/");
        }
    });
    it("uses a custom fallback", () => {
        expect(safeNext("//evil.com", "/login")).toBe("/login");
    });
});