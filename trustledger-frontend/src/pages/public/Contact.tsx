import { useEffect, useState, type FormEvent } from 'react';
import { Mail, MapPin, Phone, Send, Info } from 'lucide-react';
import { Button } from '../../components/common/Button';
import { Input, TextArea } from '../../components/common/Input';
import { contactEndpoint, errorMessage, sendContact } from '../../services/api';
import '../../styles/contact.css';

const email = import.meta.env.VITE_CONTACT_EMAIL?.trim();
const phone = import.meta.env.VITE_CONTACT_PHONE?.trim();
const address = import.meta.env.VITE_CONTACT_ADDRESS?.trim();

type Form = { name: string; email: string; subject: string; message: string };
const EMPTY: Form = { name: '', email: '', subject: '', message: '' };

function validate(f: Form): Partial<Form> {
  const e: Partial<Form> = {};
  if (f.name.trim().length < 2) e.name = 'Please enter your name.';
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email)) e.email = 'Enter a valid email address.';
  if (f.subject.trim().length < 3) e.subject = 'Add a short subject.';
  if (f.message.trim().length < 10) e.message = 'Message should be at least 10 characters.';
  return e;
}

export default function Contact() {
  const [form, setForm] = useState<Form>(EMPTY);
  const [errors, setErrors] = useState<Partial<Form>>({});
  const [status, setStatus] = useState<'idle' | 'sending' | 'ok' | 'fail'>('idle');
  const [failMsg, setFailMsg] = useState('');

  useEffect(() => {
    document.title = 'Contact - TRUSTLEDGER';
  }, []);

  const set = (k: keyof Form) => (e: { target: { value: string } }) => {
    setForm((f) => ({ ...f, [k]: e.target.value }));
    setErrors((er) => ({ ...er, [k]: undefined }));
  };

  async function submit(e: FormEvent) {
    e.preventDefault();
    const v = validate(form);
    setErrors(v);
    if (Object.keys(v).length) return;
    setStatus('sending');
    try {
      await sendContact(form);
      setStatus('ok');
      setForm(EMPTY);
    } catch (err) {
      setFailMsg(errorMessage(err));
      setStatus('fail');
    }
  }

  const hasInfo = email || phone || address;

  return (
    <div className="contact">
      <header className="ct-hero">
        <div className="container">
          <span className="ct-eyebrow reveal">Contact</span>
          <h1 className="reveal d1">Let&apos;s talk about your records</h1>
          <p className="reveal d2">Questions about setting up TRUSTLEDGER for your community? Send us a message.</p>
        </div>
      </header>

      <section className="ct-body">
        <div className="container ct-grid">
          <form className="ct-form card" onSubmit={submit} noValidate>
            <h2>Send a message</h2>

            {!contactEndpoint && (
              <div className="alert info" role="note">
                <Info size={18} style={{ flexShrink: 0, marginTop: 2 }} />
                <span>Online messages are not enabled yet: the server has no contact endpoint, so this form cannot send anything.{email ? ' Please use the email address shown instead.' : ''}</span>
              </div>
            )}
            {status === 'ok' && <div className="alert success" role="status">Thank you! Your message was sent.</div>}
            {status === 'fail' && <div className="alert error" role="alert">We could not send your message. {failMsg}</div>}

            <div className="form-grid">
              <Input label="Your name" required value={form.name} onChange={set('name')} error={errors.name} autoComplete="name" />
              <Input label="Email" type="email" required value={form.email} onChange={set('email')} error={errors.email} autoComplete="email" />
              <Input wrapperClassName="span-2" label="Subject" required value={form.subject} onChange={set('subject')} error={errors.subject} />
              <TextArea wrapperClassName="span-2" label="Message" required rows={6} value={form.message} onChange={set('message')} error={errors.message} />
            </div>
            <Button type="submit" size="lg" loading={status === 'sending'} disabled={!contactEndpoint} icon={<Send size={17} />}>
              Send message
            </Button>
          </form>

          <aside className="ct-side">
            <div className="ct-side-card">
              <h3>Contact details</h3>
              {hasInfo ? (
                <ul>
                  {email && <li><span className="ring-icon sm"><Mail size={20} /></span><div><small>Email</small><a href={`mailto:${email}`}>{email}</a></div></li>}
                  {phone && <li><span className="ring-icon sm"><Phone size={20} /></span><div><small>Phone</small><a href={`tel:${phone.replace(/\s/g, '')}`}>{phone}</a></div></li>}
                  {address && <li><span className="ring-icon sm"><MapPin size={20} /></span><div><small>Address</small><span>{address}</span></div></li>}
                </ul>
              ) : (
                <p>Contact details have not been published yet.</p>
              )}
            </div>
          </aside>
        </div>
      </section>
    </div>
  );
}
