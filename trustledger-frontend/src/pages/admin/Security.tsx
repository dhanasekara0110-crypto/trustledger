import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { KeyRound, LogOut, ShieldCheck, Smartphone, UserCog, History } from 'lucide-react';
import { Button } from '../../components/common/Button';
import { PlannedBadge } from '../../components/common/StatusBadge';
import { Loader } from '../../components/common/Loader';
import { useAuth } from '../../hooks/useAuth';
import { useFetch } from '../../hooks/useFetch';
import { auditApi } from '../../services/api';
import { formatDateTime } from '../../utils/format';
import '../../styles/security.css';

export default function Security() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  useEffect(() => { document.title = 'Security - TRUSTLEDGER'; }, []);

  const logins = useFetch(() => auditApi.list({ action: 'login', page_size: 5, ordering: '-timestamp' }), []);

  const role = user?.role ?? (user?.is_superuser ? 'Superuser' : user?.is_staff ? 'Staff administrator' : 'Administrator');
  const perms = [
    { label: 'View financial records', on: true },
    { label: 'Record payments and donations', on: true },
    { label: 'Edit or delete recorded payments', on: false, note: 'Not offered in this interface' },
    { label: 'Manage members', on: true },
  ];

  return (
    <div className="sec">
      <div className="ap-head">
        <div>
          <h1>Security</h1>
          <p>Your account, access level and sign-in protection.</p>
        </div>
      </div>

      <div className="sec-grid">
        <section className="card sec-card">
          <h3><UserCog size={19} />Account</h3>
          <dl>
            <div><dt>Username</dt><dd>{user?.username ?? '-'}</dd></div>
            <div><dt>Email</dt><dd>{user?.email || '-'}</dd></div>
            <div><dt>Role</dt><dd><span className="badge ok plain">{role}</span></dd></div>
            <div><dt>Last login</dt><dd>{user?.last_login ? formatDateTime(user.last_login) : '-'}</dd></div>
            <div><dt>Authentication</dt><dd>JWT access token</dd></div>
          </dl>
          <Button variant="outline" size="sm" icon={<LogOut size={15} />} onClick={() => { void logout(); navigate('/login', { replace: true }); }}>
            Sign out of this device
          </Button>
        </section>

        <section className="card sec-card">
          <h3><ShieldCheck size={19} />Role &amp; permissions</h3>
          <ul className="sec-perms">
            {perms.map((p) => (
              <li key={p.label} className={p.on ? 'on' : 'off'}>
                <span className="sec-tick">{p.on ? '✓' : '✕'}</span>
                <span>{p.label}{p.note && <small>{p.note}</small>}</span>
              </li>
            ))}
          </ul>
          <p className="page-note">Permissions shown describe this interface. The server enforces the real access rules.</p>
        </section>

        <section className="card sec-card">
          <h3><History size={19} />Login activity</h3>
          {logins.loading ? <Loader /> : logins.error || !logins.data?.results.length ? (
            <div className="sec-planned">
              <PlannedBadge />
              <p>Login events are not available from the server yet. The backend needs to write login entries to the audit log (action <code>login</code>).</p>
            </div>
          ) : (
            <ul className="sec-logins">
              {logins.data.results.map((l) => (
                <li key={l.id}><span>{l.actor ?? 'Unknown'}</span><time>{formatDateTime(l.timestamp)}</time></li>
              ))}
            </ul>
          )}
        </section>

        <section className="card sec-card">
          <h3><Smartphone size={19} />Multi-factor authentication</h3>
          <div className="sec-planned">
            <PlannedBadge />
            <p>MFA is not supported by the backend yet. When an MFA endpoint exists, enrolment will appear here.</p>
          </div>
          <h3 className="sec-sub"><KeyRound size={19} />Password</h3>
          <div className="sec-planned">
            <PlannedBadge />
            <p>Changing your password in-app needs a backend endpoint. Use the Django admin until then.</p>
          </div>
        </section>
      </div>
    </div>
  );
}
