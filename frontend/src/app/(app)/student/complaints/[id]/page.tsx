import { FeedbackForm } from "@/components/feedback-form";
import { StatusBadge } from "@/components/status-badge";
import { serverGet } from "@/lib/api-server";
import { categoryLabel, formatDate, type ComplaintDetail } from "@/lib/complaints";

const card = "space-y-3 rounded-xl bg-card p-4 text-sm ring-1 ring-foreground/10";

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const c = await serverGet<ComplaintDetail>(`/api/complaints/${encodeURIComponent(id)}`);
  const canRate = c.status === "Resolved" || c.status === "Closed";
  return (
    <article className="max-w-2xl space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h1 className="text-2xl font-semibold leading-tight break-words">{c.title}</h1>
        <StatusBadge status={c.status} />
      </div>

      <div className={card}>
        <dl className="grid grid-cols-[7rem_1fr] gap-y-2">
          <dt className="text-muted-foreground">Category</dt>
          <dd>{categoryLabel(c.final_category, c.predicted_category)}</dd>
          <dt className="text-muted-foreground">Priority</dt>
          <dd>{c.priority}</dd>
          <dt className="text-muted-foreground">Location</dt>
          <dd className="break-words">
            {c.building}, {c.room_detail}
          </dd>
          <dt className="text-muted-foreground">Reported</dt>
          <dd>{formatDate(c.created_at)}</dd>
          {c.assignee && (
            <>
              <dt className="text-muted-foreground">Assigned to</dt>
              <dd className="break-words">
                {c.assignee.staff_full_name} ({c.assignee.department_name})
              </dd>
            </>
          )}
        </dl>
        <p className="break-words whitespace-pre-wrap">{c.description}</p>
        {c.photo_url ? (
          // A short-lived signed link: next/image would cache it and need remote-host config.
          // eslint-disable-next-line @next/next/no-img-element
          <img src={c.photo_url} alt={`Photo for: ${c.title}`} className="aspect-video w-full rounded-lg bg-muted object-contain" />
        ) : (
          c.has_photo && <p className="text-muted-foreground">The photo could not be loaded. Reload the page to try again.</p>
        )}
      </div>

      <section aria-labelledby="timeline" className={card}>
        <h2 id="timeline" className="text-base font-semibold">
          Progress
        </h2>
        <ol className="space-y-3 border-l pl-4">
          {c.history.map((h, i) => (
            <li key={i}>
              <p className="font-medium">
                {h.old_status === h.new_status ? "Reassigned" : h.new_status}
              </p>
              <p className="text-muted-foreground">{formatDate(h.created_at)}</p>
              {h.remarks && <p className="break-words whitespace-pre-wrap">{h.remarks}</p>}
            </li>
          ))}
        </ol>
      </section>

      {c.feedback ? (
        <section aria-labelledby="feedback" className={card}>
          <h2 id="feedback" className="text-base font-semibold">
            Your feedback
          </h2>
          <p>Rating: {c.feedback.rating} of 5</p>
          {c.feedback.comment && <p className="break-words whitespace-pre-wrap">{c.feedback.comment}</p>}
        </section>
      ) : (
        canRate && (
          <section aria-labelledby="feedback" className={card}>
            <h2 id="feedback" className="text-base font-semibold">
              Rate this repair
            </h2>
            <FeedbackForm complaintId={c.id} />
          </section>
        )
      )}
    </article>
  );
}
