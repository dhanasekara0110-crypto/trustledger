export function StatusBadge({ status }: { status?: string }) {
  const active = status === 'active';
  return <span className={`badge ${active ? 'ok' : 'warn'}`}>{active ? 'Active' : status ? status[0].toUpperCase() + status.slice(1) : 'Unknown'}</span>;
}

/** Marks a UI section whose backend support is not finished. */
export function PlannedBadge({ label = 'Needs backend' }: { label?: string }) {
  return <span className="badge warn plain">{label}</span>;
}
