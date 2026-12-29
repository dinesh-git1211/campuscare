// Same nine values as the database CHECK and the backend.
export const BUILDINGS = [
    "Academic Block A",
    "Academic Block B",
    "Lab Block",
    "Library",
    "Admin Block",
    "Hostel",
    "Cafeteria",
    "Sports Complex",
    "Campus Grounds",
] as const;

const PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"];
export const PHOTO_ACCEPT = PHOTO_TYPES.join(",");
const MAX_PHOTO_BYTES = 5 * 1024 * 1024;

// Early, friendly check only: the backend inspects the real file bytes.
export function photoError(file: { type: string; size: number }): string | null {
    if (!PHOTO_TYPES.includes(file.type)) return "Choose a JPG, PNG or WEBP photo.";
    if (file.size > MAX_PHOTO_BYTES) return "The photo must be 5 MB or smaller.";
    return null;
}

// Shapes of GET /api/complaints and /api/complaints/{id}
export type ComplaintSummary = {
    id: string;
    title: string;
    building: string;
    room_detail: string;
    status: string;
    predicted_category: string;
    final_category: string | null;
    priority: string;
    created_at: string;
};

export type ComplaintDetail = ComplaintSummary & {
    description: string;
    has_photo: boolean;
    photo_url: string | null;
    history: { old_status: string | null; new_status: string; remarks: string | null; created_at: string }[];
    assignee: { staff_full_name: string; department_name: string } | null;
    feedback: { rating: number; comment: string | null } | null;
};

export function categoryLabel(finalCategory: string | null, predicted: string): string {
    if (finalCategory) return finalCategory;
    return predicted === "Unclassified" ? "Awaiting review" : `${predicted} (AI Suggested)`;
}

// Fixed time zone: the server would otherwise format in its own (UTC once deployed).
export function formatDate(iso: string): string {
    return new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Kolkata" }).format(new Date(iso));
}
