import { useEffect, useState } from 'react';
import { Building2, Palette, UserRound, LockKeyhole } from 'lucide-react';
import { PlannedBadge } from '../../components/common/StatusBadge';
import { useAuth } from '../../hooks/useAuth';
import '../../styles/settings.css';

export const DENSITY_KEY = 'tl_density';

function readDensity(): 'comfortable' | 'compact' {
  try {
    return localStorage.getItem(DENSITY_KEY) === 'compact' ? 'compact' : 'comfortable';
  } catch {
    return 'comfortable';
  }
}

export default function Settings() {
  const { user } = useAuth();
  const [density, setDensity] = useState(readDensity);

  useEffect(() => { document.title = 'Settings - TRUSTLEDGER'; }, []);
  useEffect(() => {
    document.documentElement.dataset.density = density;
    try { localStorage.setItem(DENSITY_KEY, density); } catch { /* storage unavailable */ }
  }, [density]);

  const name = [user?.first_name, user?.last_name].filter(Boolean).join(' ');

  return (
    <div className="set">
      <div className="ap-head">
        <div>
          <h1>Settings</h1>
          <p>Only settings the backend supports are editable. Everything else is clearly marked.</p>
        </div>
      </div>

      <div className="set-stack">
        <section className="card set-card">
          <header><span className="ring-icon sm"><UserRound size={20} /></span><div><h3>Profile</h3><p>Your administrator profile, as provided by the server.</p></div></header>
          <dl className="set-rows">
            <div><dt>Username</dt><dd>{user?.username ?? '-'}</dd></div>
            <div><dt>Name</dt><dd>{name || '-'}</dd></div>
            <div><dt>Email</dt><dd>{user?.email || '-'}</dd></div>
          </dl>
          <div className="set-foot"><PlannedBadge label="Editing needs backend" /><span>A profile update endpoint is required before these fields can be changed here.</span></div>
        </section>

        <section className="card set-card">
          <header><span className="ring-icon sm"><Building2 size={20} /></span><div><h3>Organization</h3><p>Name, logo and contact details shown to your members.</p></div></header>
          <div className="set-foot"><PlannedBadge /><span>No organization settings endpoint exists yet, so nothing is editable or invented here.</span></div>
        </section>

        <section className="card set-card">
          <header><span className="ring-icon sm"><Palette size={20} /></span><div><h3>Application preferences</h3><p>Saved in this browser only.</p></div></header>
          <fieldset className="set-seg">
            <legend className="sr-only">Table density</legend>
            {(['comfortable', 'compact'] as const).map((d) => (
              <label key={d} className={density === d ? 'on' : ''}>
                <input type="radio" name="density" value={d} checked={density === d} onChange={() => setDensity(d)} />
                <span>{d === 'comfortable' ? 'Comfortable tables' : 'Compact tables'}</span>
              </label>
            ))}
          </fieldset>
        </section>

        <section className="card set-card">
          <header><span className="ring-icon sm"><LockKeyhole size={20} /></span><div><h3>Account</h3><p>Password and sign-in options.</p></div></header>
          <div className="set-foot"><PlannedBadge /><span>Password change and account deletion need backend endpoints. Sign out lives under Security.</span></div>
        </section>
      </div>
    </div>
  );
}
