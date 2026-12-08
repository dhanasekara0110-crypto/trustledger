import { useEffect, useState, type FormEvent } from 'react';
import { HeartHandshake, Plus, Search } from 'lucide-react';
import { Button } from '../../components/common/Button';
import { Input } from '../../components/common/Input';
import { Modal } from '../../components/common/Modal';
import { Loader } from '../../components/common/Loader';
import { EmptyState, ErrorState } from '../../components/common/EmptyState';
import { Pagination } from '../../components/common/Pagination';
import { useDebounce } from '../../hooks/useDebounce';
import { useFetch } from '../../hooks/useFetch';
import { PAGE_SIZE, donationsApi, errorMessage, fieldErrors } from '../../services/api';
import { formatDate, formatMoney, todayISO, toNumber } from '../../utils/format';
import '../../styles/donations.css';

export default function Donations() {
  const [search, setSearch] = useState('');
  const q = useDebounce(search);
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [page, setPage] = useState(1);
  const [adding, setAdding] = useState(false);

  useEffect(() => { document.title = 'Donations - TRUSTLEDGER'; }, []);
  useEffect(() => setPage(1), [q, from, to]);

  const { data, loading, error, reload } = useFetch(
    () => donationsApi.list({ search: q, date_from: from, date_to: to, ordering: '-date', page }),
    [q, from, to, page],
  );
  const pageTotal = (data?.results ?? []).reduce((s, d) => s + toNumber(d.amount), 0);

  return (
    <div className="don">
      <div className="ap-head">
        <div>
          <h1>Donations</h1>
          <p>Gifts from donors, kept apart from regular member contributions.</p>
        </div>
        <div className="ap-actions">
          <Button icon={<Plus size={17} />} onClick={() => setAdding(true)}>Record donation</Button>
        </div>
      </div>

      <div className="don-banner">
        <span className="don-seal"><HeartHandshake size={26} /></span>
        <div>
          <strong>Separate from member payments</strong>
          <p>Donations never count towards a member&apos;s contribution history.</p>
        </div>
        {data && data.results.length > 0 && <div className="don-sum"><small>On this page</small><b>{formatMoney(pageTotal)}</b></div>}
      </div>

      <div className="card don-card">
        <div className="don-filters">
          <div className="control don-search">
            <span className="lead"><Search size={18} /></span>
            <input type="search" placeholder="Search donor or purpose" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search donations" />
          </div>
          <label className="don-date">From<input type="date" value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} /></label>
          <label className="don-date">To<input type="date" value={to} min={from || undefined} onChange={(e) => setTo(e.target.value)} /></label>
        </div>

        {loading ? <Loader label="Loading donations..." /> : error ? <ErrorState message={error} onRetry={reload} /> :
          !data?.results.length ? (
            <EmptyState title="No donations found" text={q || from || to ? 'Nothing matches these filters.' : 'Record a donation to see it here.'}
              action={<Button icon={<Plus size={16} />} onClick={() => setAdding(true)}>Record donation</Button>} />
          ) : (
            <>
              <div className="table-wrap">
                <table className="table">
                  <thead><tr><th>Date</th><th>Donor</th><th>Purpose</th><th className="num">Amount</th></tr></thead>
                  <tbody>
                    {data.results.map((d) => (
                      <tr key={d.id}>
                        <td className="strong">{formatDate(d.date)}</td>
                        <td><span className="strong">{d.donor_name}</span>{d.donor_phone && <small className="don-sub">{d.donor_phone}</small>}</td>
                        <td className="muted">{d.purpose || '-'}</td>
                        <td className="num">{formatMoney(d.amount)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={page} count={data.count} pageSize={PAGE_SIZE} onChange={setPage} />
            </>
          )}
      </div>

      {adding && <DonationForm onClose={() => setAdding(false)} onSaved={() => { setAdding(false); reload(); }} />}
    </div>
  );
}

function DonationForm({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState({ donor_name: '', donor_phone: '', amount: '', date: todayISO(), purpose: '' });
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [apiErr, setApiErr] = useState('');
  const [saving, setSaving] = useState(false);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => {
    setF((p) => ({ ...p, [k]: e.target.value }));
    setErrs((x) => ({ ...x, [k]: '' }));
  };

  async function submit(e: FormEvent) {
    e.preventDefault();
    const v: Record<string, string> = {};
    if (f.donor_name.trim().length < 2) v.donor_name = 'Enter the donor\'s name.';
    if (!(toNumber(f.amount) > 0)) v.amount = 'Enter an amount greater than zero.';
    if (!f.date) v.date = 'Choose the date.';
    else if (f.date > todayISO()) v.date = 'Date cannot be in the future.';
    setErrs(v);
    if (Object.keys(v).length) return;
    setSaving(true);
    setApiErr('');
    try {
      await donationsApi.create({
        donor_name: f.donor_name.trim(), donor_phone: f.donor_phone.trim() || undefined,
        amount: toNumber(f.amount), date: f.date, purpose: f.purpose.trim() || undefined,
      });
      onSaved();
    } catch (err) {
      setErrs((x) => ({ ...x, ...fieldErrors(err) }));
      setApiErr(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal open title="Record donation" onClose={onClose}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button type="submit" form="don-form" loading={saving}>Save donation</Button></>}>
      <form id="don-form" onSubmit={submit} noValidate>
        {apiErr && <div className="alert error" role="alert" style={{ marginBottom: 16 }}>{apiErr}</div>}
        <div className="form-grid">
          <Input wrapperClassName="span-2" label="Donor name" required value={f.donor_name} onChange={set('donor_name')} error={errs.donor_name} />
          <Input label="Donor phone" value={f.donor_phone} onChange={set('donor_phone')} error={errs.donor_phone} inputMode="tel" placeholder="Optional" />
          <Input label="Amount" required type="number" inputMode="decimal" min="0.01" step="0.01" value={f.amount} onChange={set('amount')} error={errs.amount} />
          <Input label="Date" required type="date" max={todayISO()} value={f.date} onChange={set('date')} error={errs.date} />
          <Input label="Purpose" value={f.purpose} onChange={set('purpose')} error={errs.purpose} placeholder="e.g. Temple repairs" />
        </div>
      </form>
    </Modal>
  );
}
