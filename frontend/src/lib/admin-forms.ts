// Friendly text for a failed API call. Our backend already sends plain sentences for 4xx and 502.
export function errorMessage(status: number, detail: unknown): string {
    if (typeof detail === "string" && status !== 500) return detail;
    if (status === 422) return "Please check the values you entered."; // validation errors arrive as a list
    if (status === 403) return "You are not allowed to do that.";
    return "Something went wrong. Please try again.";
}
