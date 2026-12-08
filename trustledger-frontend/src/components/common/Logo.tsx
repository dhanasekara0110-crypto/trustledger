import { Link } from 'react-router-dom';

interface Props {
  to?: string;
  tone?: 'light' | 'dark';
}

/** Brand mark: ring (Poseify motif) + check, in the Studiova lime. */
export function Logo({ to = '/', tone = 'light' }: Props) {
  return (
    <Link to={to} className="tl-logo" aria-label="TRUSTLEDGER home" style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}>
      <svg width="34" height="34" viewBox="0 0 64 64" aria-hidden>
        <rect width="64" height="64" rx="18" fill={tone === 'light' ? '#1C3D5A' : '#142B45'} />
        <circle cx="32" cy="32" r="17" fill="none" stroke="#C1FF72" strokeWidth="5" />
        <path d="M24 32.5l6 6 11-12" fill="none" stroke="#159A75" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span
        style={{
          fontFamily: 'var(--font-display)', fontWeight: 700, letterSpacing: '0.14em', fontSize: 20,
          color: tone === 'light' ? '#fff' : 'var(--navy)',
        }}
      >
        TRUST<span style={{ color: 'var(--lime)' }}>LEDGER</span>
      </span>
    </Link>
  );
}
