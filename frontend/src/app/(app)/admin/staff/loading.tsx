// Same header and row heights as the page, so nothing jumps when the data arrives.
export default function Loading() {
  return (
    <div role="status" className="space-y-4">
      <span className="sr-only">Loading staff…</span>
      <div className="h-14 w-72 max-w-full animate-pulse rounded-lg bg-muted motion-reduce:animate-none" />
      {Array.from({ length: 5 }, (_, i) => (
        <div key={i} className="h-16 animate-pulse rounded-xl bg-muted motion-reduce:animate-none" />
      ))}
    </div>
  );
}
