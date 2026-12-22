import { describe, expect, it } from "vitest";
import { errorMessage } from "./admin-forms";

describe("errorMessage", () => {
    it("shows the backend sentence for 4xx and 502", () => {
        expect(errorMessage(409, "That staff code is already in use.")).toBe("That staff code is already in use.");
        expect(errorMessage(502, "Could not update the login account. No changes were saved.")).toContain("No changes were saved");
    });
    it("never shows a 500 detail", () => {
        expect(errorMessage(500, "SELECT * FROM secret")).toBe("Something went wrong. Please try again.");
    });
    it("turns a validation list into one sentence", () => {
        expect(errorMessage(422, [{ loc: ["body", "email"], msg: "bad" }])).toBe("Please check the values you entered.");
    });
    it("handles 403 and unknown failures", () => {
        expect(errorMessage(403, undefined)).toBe("You are not allowed to do that.");
        expect(errorMessage(503, null)).toBe("Something went wrong. Please try again.");
    });
});
