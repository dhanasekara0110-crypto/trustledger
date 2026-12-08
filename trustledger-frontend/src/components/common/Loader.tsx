interface Props {
  label?: string;
  variant?: 'inline' | 'page' | 'fullscreen';
}

export function Loader({ label = 'Loading...', variant = 'inline' }: Props) {
  return (
    <div className={`loader ${variant === 'inline' ? '' : variant}`} role="status" aria-live="polite">
      <span className="ring" />
      <span>{label}</span>
    </div>
  );
}
