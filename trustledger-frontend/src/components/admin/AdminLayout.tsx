import { useEffect, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { AdminSidebar } from './AdminSidebar';
import { AdminHeader } from './AdminHeader';
import '../../styles/admin-layout.css';

export function AdminLayout() {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  useEffect(() => {
    // restore the table-density preference saved from Settings
    try {
      document.documentElement.dataset.density = localStorage.getItem('tl_density') === 'compact' ? 'compact' : 'comfortable';
    } catch { /* storage unavailable */ }
  }, []);
  useEffect(() => {
    setOpen(false);
    window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <div className="a-shell">
      <AdminSidebar open={open} onClose={() => setOpen(false)} />
      <div className="a-main">
        <AdminHeader onMenu={() => setOpen(true)} />
        <main className="a-content" id="main">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
