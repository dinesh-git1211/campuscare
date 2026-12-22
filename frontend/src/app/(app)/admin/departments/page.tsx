import { DepartmentsManager } from "@/components/departments-manager";
import type { Department } from "@/lib/admin-types";
import { serverGet } from "@/lib/api-server";

export default async function Page() {
  const departments = await serverGet<Department[]>("/api/departments");
  return (
    <section className="space-y-4">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold leading-tight">Departments</h1>
        <p className="text-sm text-muted-foreground">The six complaint categories. You can edit what each covers or turn one off.</p>
      </div>
      <DepartmentsManager initial={departments} />
    </section>
  );
}
