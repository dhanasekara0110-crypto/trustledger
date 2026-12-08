import { useEffect, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Lock } from 'lucide-react';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { authApi, errorMessage } from '../../services/api';
import '../../styles/login.css';

export default function ResetPassword() {
  const [params] = useSearchParams();
  const uid = params.get('uid') ?? '';
  const token = params.get('token') ?? '';
  const [pw, setPw] = useState('');
  const [pw2, setPw2] = useState('');
  const [done, setDone] = useState(false);
  const [err, setErr] = useState('');
  const [loading, setLoading] = useState(false);
  useEffect(() => { document.title = 'Choose new password - TRUSTLEDGER'; }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setErr('');
    if (!uid || !token) return setErr('This reset link is incomplete. Request a new one.');
    if (pw !== pw2) return setErr('The two passwords do not match.');
    setLoading(true);
    try {
      await authApi.confirmReset(uid, token, pw);
      setDone(true);
    } catch (x) {
      setErr(errorMessage(x));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login">
      <div className="lg-form-side" style={{ margin: '0 auto' }}>
        <form className="lg-card" onSubmit={submit} noValidate>
          <h1>Choose a new password</h1>
          {done ? (
            <div className="alert" role="status">Password changed. You can now sign in.</div>
          ) : (
            <>
              {err && <div className="alert error" role="alert">{err}</div>}
              <Input label="New password" type="password" autoComplete="new-password" required value={pw}
                leading={<Lock size={18} />} onChange={(e) => setPw(e.target.value)} />
              <Input label="Confirm password" type="password" autoComplete="new-password" required value={pw2}
                leading={<Lock size={18} />} onChange={(e) => setPw2(e.target.value)} />
              <Button type="submit" size="lg" block loading={loading}>Change password</Button>
            </>
          )}
          <p className="lg-sub"><Link to="/login">Back to sign in</Link></p>
        </form>
      </div>
    </div>
  );
}
