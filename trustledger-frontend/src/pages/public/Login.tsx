import { useEffect, useState, type FormEvent } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Eye, EyeOff, Lock, ShieldCheck, User } from 'lucide-react';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { useAuth } from '../../hooks/useAuth';
import { errorMessage } from '../../services/api';
import '../../styles/login.css';

export default function Login() {
  const { login, verifyMfa, isAuthenticated } = useAuth();
  const [mfaToken, setMfaToken] = useState<string | null>(null);
  const [code, setCode] = useState('');
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [show, setShow] = useState(false);
  const [errors, setErrors] = useState<{ username?: string; password?: string }>({});
  const [apiError, setApiError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    document.title = 'Admin login - TRUSTLEDGER';
  }, []);

  if (isAuthenticated) return <Navigate to={from && from.startsWith('/admin') ? from : '/admin'} replace />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    const v: typeof errors = {};
    if (!username.trim()) v.username = 'Enter your username.';
    if (!password) v.password = 'Enter your password.';
    setErrors(v);
    setApiError('');
    if (Object.keys(v).length) return;
    setLoading(true);
    try {
      if (mfaToken) {
        if (!/^\d{6}$/.test(code.trim())) throw new Error('Enter the 6-digit code from your authenticator app.');
        await verifyMfa(mfaToken, code.trim());
      } else {
        const step = await login(username.trim(), password);
        if (step) {
          setMfaToken(step.mfaToken);
          return;
        }
      }
      navigate(from && from.startsWith('/admin') ? from : '/admin', { replace: true });
    } catch (err) {
      setApiError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login">
      <div className="lg-panel" aria-hidden>
        <span className="lg-ring r1" /><span className="lg-ring r2" />
        <div className="lg-panel-copy">
          <span className="ring-icon"><ShieldCheck size={30} /></span>
          <h2>Records you can stand behind</h2>
          <p>Sign in to record payments, manage members and review the audit trail.</p>
        </div>
      </div>

      <div className="lg-form-side">
        <form className="lg-card" onSubmit={submit} noValidate>
          <h1>Admin login</h1>
          <p className="lg-sub">Authorised administrators only.</p>

          {apiError && <div className="alert error" role="alert">{apiError}</div>}

          {mfaToken ? (
            <Input
              label="Authentication code" required autoComplete="one-time-code" inputMode="numeric" maxLength={6}
              value={code} onChange={(e) => setCode(e.target.value)} leading={<ShieldCheck size={18} />}
            />
          ) : (<>
          <Input
            label="Username" required autoComplete="username" value={username} leading={<User size={18} />}
            onChange={(e) => { setUsername(e.target.value); setErrors((x) => ({ ...x, username: undefined })); }}
            error={errors.username}
          />
          <Input
            label="Password" required autoComplete="current-password" type={show ? 'text' : 'password'} value={password}
            leading={<Lock size={18} />}
            trailing={
              <button type="button" onClick={() => setShow((s) => !s)} aria-label={show ? 'Hide password' : 'Show password'}>
                {show ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            }
            onChange={(e) => { setPassword(e.target.value); setErrors((x) => ({ ...x, password: undefined })); }}
            error={errors.password}
          />
          </>)}
          <Button type="submit" size="lg" block loading={loading}>{loading ? 'Signing in...' : mfaToken ? 'Verify' : 'Sign in'}</Button>
          {!mfaToken && <p className="lg-sub"><Link to="/forgot-password">Forgot password?</Link></p>}
        </form>
      </div>
    </div>
  );
}
