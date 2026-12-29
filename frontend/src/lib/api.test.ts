import { afterEach, describe, expect, it, vi } from "vitest";
import { apiFetch } from "./api";

afterEach(() => vi.unstubAllGlobals());

async function contentType(body: BodyInit) {
    const fetchMock = vi.fn().mockResolvedValue({ status: 200 });
    vi.stubGlobal("fetch", fetchMock);
    await apiFetch("/x", "token", { method: "POST", body });
    return (fetchMock.mock.calls[0][1].headers as Headers).get("Content-Type");
}

describe("apiFetch Content-Type", () => {
    it("is JSON for string bodies", async () => {
        expect(await contentType("{}")).toBe("application/json");
    });
    it("is left to the browser for FormData", async () => {
        expect(await contentType(new FormData())).toBeNull();
    });
});
