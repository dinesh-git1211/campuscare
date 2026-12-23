// Only allow same-site paths, so "?next=" can never send a user to another website.
export function safeNext(next: string | null | undefined, fallback = "/"): string {
    if (!next) return fallback;
    if (!next.startsWith("/")) return fallback; // blocks https://evil.com, javascript:, evil.com
    if (next.startsWith("//")) return fallback; // protocol-relative URL
    if (next.includes("\\")) return fallback; // "/\evil.com" is treated like "//evil.com" by browsers
    if (/[\u0000-\u001f]/.test(next)) return fallback; // control characters / header tricks
    return next;
}