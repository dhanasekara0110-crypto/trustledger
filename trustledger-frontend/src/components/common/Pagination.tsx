import { ChevronLeft, ChevronRight } from 'lucide-react';

interface Props {
  page: number;
  count: number;
  pageSize: number;
  onChange: (p: number) => void;
}

export function Pagination({ page, count, pageSize, onChange }: Props) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (count === 0) return null;
  const from = (page - 1) * pageSize + 1;
  const to = Math.min(page * pageSize, count);
  const window: number[] = [];
  for (let p = Math.max(1, page - 1); p <= Math.min(pages, page + 1); p++) window.push(p);

  return (
    <nav className="pagination" aria-label="Pagination">
      <span className="info">Showing {from}-{to} of {count}</span>
      <div className="pages">
        <button disabled={page <= 1} onClick={() => onChange(page - 1)} aria-label="Previous page"><ChevronLeft size={16} /></button>
        {window[0] > 1 && <button onClick={() => onChange(1)}>1</button>}
        {window.map((p) => (
          <button key={p} className={p === page ? 'current' : ''} aria-current={p === page ? 'page' : undefined} onClick={() => onChange(p)}>
            {p}
          </button>
        ))}
        {window[window.length - 1] < pages && <button onClick={() => onChange(pages)}>{pages}</button>}
        <button disabled={page >= pages} onClick={() => onChange(page + 1)} aria-label="Next page"><ChevronRight size={16} /></button>
      </div>
    </nav>
  );
}
