import { describe, expect, it } from "vitest";
import { categoryLabel, formatDate, photoError } from "./complaints";

describe("photoError", () => {
    it("accepts the three image types up to 5 MB", () => {
        for (const type of ["image/jpeg", "image/png", "image/webp"]) {
            expect(photoError({ type, size: 5 * 1024 * 1024 })).toBeNull();
        }
    });
    it("rejects other types and larger files", () => {
        expect(photoError({ type: "image/heic", size: 10 })).toContain("JPG");
        expect(photoError({ type: "image/png", size: 5 * 1024 * 1024 + 1 })).toContain("5 MB");
    });
});

describe("categoryLabel", () => {
    it("shows the admin's decision, else the AI suggestion, else awaiting review", () => {
        expect(categoryLabel("Plumbing", "Electrical")).toBe("Plumbing");
        expect(categoryLabel(null, "Electrical")).toBe("Electrical (AI Suggested)");
        expect(categoryLabel(null, "Unclassified")).toBe("Awaiting review");
    });
});

describe("formatDate", () => {
    it("uses Indian time", () => {
        expect(formatDate("2027-01-01T20:00:00Z")).toContain("2 Jan 2027");
    });
});
