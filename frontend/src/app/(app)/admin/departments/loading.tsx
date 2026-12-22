// Same grid as the page, so nothing jumps when the data arrives.
export default function Loading() {
  return (
    <div role="status" className="space-y-4">
      <span className="sr-only">Loading departments…</span>
      <div className="h-14 w-72 max-w-full animate-pulse rounded-lg bg-muted motion-reduce:animate-none" />
      <div className="grid gap-4 md:grid-cols-2">
        {Array.from({ length: 6 }, (_, i) => (
          <div key={i} className="h-52 animate-pulse rounded-xl bg-muted motion-reduce:animate-none" />
        ))}
      </div>
    </div>
  );
}
