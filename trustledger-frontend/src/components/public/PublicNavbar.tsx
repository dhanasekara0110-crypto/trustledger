import { useEffect, useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { Menu, X, LogIn, LayoutDashboard } from 'lucide-react';
import { Logo } from '../common/Logo';
import { LinkButton } from '../common/Button';
import { useAuth } from '../../hooks/useAuth';
import '../../styles/public-navbar.css';

const LINKS = [
  { to: '/', label: 'Home', end: true },
  { to: '/about', label: 'About' },
  { to: '/contact', label: 'Contact' },
];

export function PublicNavbar() {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const { pathname } = useLocation();
  const { isAuthenticated } = useAuth();

  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 24);
    on();
    window.addEventListener('scroll', on, { passive: true });
    return () => window.removeEventListener('scroll', on);
  }, []);

  return (
    <header className={`pnav ${scrolled || open ? 'solid' : ''}`}>
      <div className="container pnav-inner">
        <Logo />
        <nav className={`pnav-links ${open ? 'open' : ''}`} aria-label="Main">
          {LINKS.map((l) => (
            <NavLink key={l.to} to={l.to} end={l.end} className={({ isActive }) => (isActive ? 'active' : '')}>
              {l.label}
            </NavLink>
          ))}
          <div className="pnav-cta">
            {isAuthenticated ? (
              <LinkButton to="/admin" variant="lime" size="sm" icon={<LayoutDashboard size={16} />}>Dashboard</LinkButton>
            ) : (
              <LinkButton to="/login" variant="lime" size="sm" icon={<LogIn size={16} />}>Admin login</LinkButton>
            )}
          </div>
        </nav>
        <button className="pnav-toggle" onClick={() => setOpen((o) => !o)} aria-label={open ? 'Close menu' : 'Open menu'} aria-expanded={open}>
          {open ? <X size={22} /> : <Menu size={22} />}
        </button>
      </div>
    </header>
  );
}
