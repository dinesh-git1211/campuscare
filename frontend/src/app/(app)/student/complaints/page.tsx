import Link from "next/link";
import { authLinkClass } from "@/components/auth-card";
import { StatusBadge } from "@/components/status-badge";
import { serverGet } from "@/lib/api-server";
import { categoryLabel, formatDate, type ComplaintSummary } from "@/lib/complaints";

export default async function Page() {
  const complaints = await serverGet<ComplaintSummary[]>("/api/complaints");
  return (
    <section className="space-y-4">
      <h1 className="text-2xl font-semibold leading-tight">My complaints</h1>
      {complaints.length === 0 ? (
        <div className="rounded-xl bg-card p-4 text-sm ring-1 ring-foreground/10">
          <p>You have not reported anything yet.</p>
          <Link href="/student/complaints/new" className={authLinkClass}>
            Report a problem
          </Link>
        </div>
      ) : (
        <ul className="space-y-3">
          {complaints.map((c) => (
            <li key={c.id}>
              <Link
                href={`/student/complaints/${c.id}`}
                className="block space-y-1 rounded-xl bg-card p-4 text-sm ring-1 ring-foreground/10 outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring"
              >
                <span className="flex flex-wrap items-start justify-between gap-2">
                  <span className="text-base font-semibold break-words">{c.title}</span>
                  <StatusBadge status={c.status} />
                </span>
                <span className="block">
                  {categoryLabel(c.final_category, c.predicted_category)} · Priority: {c.priority}
                </span>
                <span className="block break-words text-muted-foreground">
                  {c.building}, {c.room_detail} · {formatDate(c.created_at)}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
