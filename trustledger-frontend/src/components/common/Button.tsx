import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { Link, type LinkProps } from 'react-router-dom';

type Variant = 'primary' | 'lime' | 'outline' | 'outline-light' | 'ghost' | 'danger';
type Size = 'sm' | 'md' | 'lg';

interface Common {
  variant?: Variant;
  size?: Size;
  block?: boolean;
  icon?: ReactNode;
  children?: ReactNode;
  className?: string;
}

const cls = ({ variant = 'primary', size = 'md', block, className }: Common) =>
  ['btn', `btn-${variant}`, size !== 'md' ? `btn-${size}` : '', block ? 'btn-block' : '', className ?? ''].filter(Boolean).join(' ');

export function Button({
  variant,
  size,
  block,
  icon,
  className,
  loading,
  children,
  disabled,
  type = 'button',
  ...rest
}: Common & { loading?: boolean } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button {...rest} type={type} disabled={disabled || loading} className={cls({ variant, size, block, className })}>
      {loading ? <span className="btn-spinner" aria-hidden /> : icon}
      {children}
    </button>
  );
}

export function LinkButton({
  variant,
  size,
  block,
  icon,
  className,
  children,
  ...rest
}: Common & Omit<LinkProps, 'className'>) {
  return (
    <Link {...rest} className={cls({ variant, size, block, className })}>
      {icon}
      {children}
    </Link>
  );
}
