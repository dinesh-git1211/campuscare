export function StatusBadge({ status }: { status: string }) {
  return <span className="rounded-md bg-secondary px-2 py-0.5 text-xs font-medium whitespace-nowrap text-secondary-foreground">{status}</span>;
}
