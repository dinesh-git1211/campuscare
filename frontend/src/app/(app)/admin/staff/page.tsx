import { StaffManager } from "@/components/staff-manager";
import type { Department, Staff } from "@/lib/admin-types";
import { serverGet } from "@/lib/api-server";

export default async function Page() {
  const [staff, departments] = await Promise.all([serverGet<Staff[]>("/api/staff"), serverGet<Department[]>("/api/departments")]);
  return <StaffManager initial={staff} departments={departments} />;
}
