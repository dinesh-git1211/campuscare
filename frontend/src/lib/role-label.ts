// Human-readable role names for the UI. The database values stay as they are.
export function roleLabel(role: string): string {
  switch (role) {
    case "student":
      return "Student";
    case "staff":
      return "Staff";
    case "university_admin":
      return "University Admin";
    default:
      return role;
  }
}
