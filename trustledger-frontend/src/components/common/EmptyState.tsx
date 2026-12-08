import type { ReactNode } from 'react';

interface Props {
  title: string;
  text?: string;
  action?: ReactNode;
}

export function EmptyState({ title, text, action }: Props) {
  return (
    <div className="empty">
      <svg className="art" viewBox="0 0 96 96" aria-hidden>
        <circle cx="48" cy="48" r="44" fill="#e4f6ef" />
        <circle cx="48" cy="48" r="30" fill="none" stroke="#142B45" strokeWidth="9" opacity="0.9" />
        <circle cx="48" cy="48" r="30" fill="none" stroke="#C1FF72" strokeWidth="9" strokeDasharray="46 143" strokeLinecap="round" />
        <path d="M40 49l6 6 11-12" fill="none" stroke="#159A75" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <h3>{title}</h3>
      {text && <p>{text}</p>}
      {action && <div className="act">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="empty">
      <h3>Couldn&apos;t load this data</h3>
      <p>{message}</p>
      {onRetry && (
        <div className="act">
          <button className="btn btn-outline btn-sm" onClick={onRetry} type="button">
            Try again
          </button>
        </div>
      )}
    </div>
  );
}
