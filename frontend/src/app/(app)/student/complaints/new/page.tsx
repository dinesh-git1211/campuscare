import { ComplaintForm } from "@/components/complaint-form";

export default function Page() {
  return (
    <section className="max-w-xl space-y-4">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold leading-tight">New complaint</h1>
        <p className="text-sm text-muted-foreground">Tell us what needs fixing and where.</p>
      </div>
      <div className="rounded-xl bg-card p-4 ring-1 ring-foreground/10">
        <ComplaintForm />
      </div>
    </section>
  );
}
