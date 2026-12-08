import { useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Mail } from 'lucide-react';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { authApi, errorMessage } from '../../services/api';
import '../../styles/login.css';

export default function ForgotPassword() {
  const [email, setEmail] = useState('');
  const [done, setDone] = useState(false);
  const [err, setErr] = useState('');
  const [loading, setLoading] = useState(false);
  useEffect(() => { document.title = 'Reset password - TRUSTLEDGER'; }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setErr('');
    if (!email.trim()) return setErr('Enter your email address.');
    setLoading(true);
    try {
      await authApi.requestReset(email.trim());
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
          <h1>Reset password</h1>
          {done ? (
            <div className="alert" role="status">If that email belongs to an administrator, a reset link has been sent.</div>
          ) : (
            <>
              <p className="lg-sub">Enter your administrator email address.</p>
              {err && <div className="alert error" role="alert">{err}</div>}
              <Input label="Email" type="email" required autoComplete="email" value={email}
                leading={<Mail size={18} />} onChange={(e) => setEmail(e.target.value)} />
              <Button type="submit" size="lg" block loading={loading}>Send reset link</Button>
            </>
          )}
          <p className="lg-sub"><Link to="/login">Back to sign in</Link></p>
        </form>
      </div>
    </div>
  );
}
