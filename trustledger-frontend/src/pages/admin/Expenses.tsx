import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Download, Plus, Search, Undo2 } from 'lucide-react';
import { Button } from '../../components/common/Button';
import { Input, Select, TextArea } from '../../components/common/Input';
import { Modal } from '../../components/common/Modal';
import { Loader } from '../../components/common/Loader';
import { EmptyState, ErrorState } from '../../components/common/EmptyState';
import { Pagination } from '../../components/common/Pagination';
import { useAuth } from '../../hooks/useAuth';
import { useDebounce } from '../../hooks/useDebounce';
import { useFetch } from '../../hooks/useFetch';
import { PAGE_SIZE, api, errorMessage, expensesApi, fieldErrors, isDuplicateSuspected } from '../../services/api';
import type { Expense } from '../../types';
import { METHOD_LABEL, formatDate, formatMoney, todayISO } from '../../utils/format';
import '../../styles/expenses.css';

const METHODS = ['cash', 'upi'] as const;

export default function Expenses() {
  const { can } = useAuth();
  const [search, setSearch] = useState('');
  const q = useDebounce(search);
  const [category, setCategory] = useState('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [page, setPage] = useState(1);
  const [adding, setAdding] = useState(false);
  const [reversing, setReversing] = useState<Expense | null>(null);

  useEffect(() => { document.title = 'Expenses - TRUSTLEDGER'; }, []);
  useEffect(() => setPage(1), [q, category, from, to]);

  const cats = useFetch(() => expensesApi.categories(), []);
  // Every figure on this page is computed by the server, never added up in the browser.
  const summary = useFetch(() => expensesApi.summary({ date_from: from, date_to: to }), [from, to]);
  const { data, loading, error, reload } = useFetch(
    () => expensesApi.list({ search: q, category, date_from: from, date_to: to, page }),
    [q, category, from, to, page],
  );
  const refresh = () => { reload(); summary.reload(); };
  const bal = summary.data?.balance;

  return (
    <div className="exp">
      <div className="ap-head">
        <div>
          <h1>Expenses</h1>
          <p>Money paid out. Every expense is deducted from member payments plus donations. Mistakes are reversed, never deleted.</p>
        </div>
        <div className="ap-actions">
          {can('reports.export') && (
            <Button variant="outline" icon={<Download size={16} />} onClick={() => void downloadExpenses(q, category, from, to)}>Export Excel</Button>
          )}
          {can('expenses.record') && <Button icon={<Plus size={17} />} onClick={() => setAdding(true)}>Record expense</Button>}
        </div>
      </div>

      <section className="exp-banner" aria-label="Balance">
        <div className="exp-tile"><small>Member payments</small><b>{bal ? formatMoney(bal.payments.total) : '...'}</b></div>
        <div className="exp-tile"><small>Donations</small><b>{bal ? formatMoney(bal.donations.total) : '...'}</b></div>
        <div className="exp-tile out"><small>Expenses</small><b>{bal ? formatMoney(bal.expenses.total) : '...'}</b></div>
        <div className="exp-tile net">
          <small>Available balance</small>
          <b>{bal ? formatMoney(bal.available.total) : '...'}</b>
          {bal && <div className="exp-split">Cash {formatMoney(bal.available.cash)} · UPI {formatMoney(bal.available.upi)}</div>}
        </div>
      </section>
      {summary.error && <div className="alert info" style={{ marginBottom: 16 }}>Totals unavailable: {summary.error}</div>}

      <div className="card exp-card">
        <div className="exp-filters">
          <div className="control exp-search">
            <span className="lead"><Search size={18} /></span>
            <input type="search" placeholder="Search payee, bill no. or note" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search expenses" />
          </div>
          <select className="exp-select" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Filter by category">
            <option value="">All categories</option>
            {cats.data?.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
          </select>
          <label className="exp-date">From<input type="date" value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} /></label>
          <label className="exp-date">To<input type="date" value={to} min={from || undefined} onChange={(e) => setTo(e.target.value)} /></label>
        </div>
        {summary.data && summary.data.by_category.length > 0 && (
          <div className="exp-cats" aria-label="Spending by category">
            <span>In range: {formatMoney(summary.data.range_total)}</span>
            {summary.data.by_category.map((c) => <span key={c.category}>{c.label}: {formatMoney(c.total)}</span>)}
          </div>
        )}

        {loading ? <Loader label="Loading expenses..." /> : error ? <ErrorState message={error} onRetry={reload} /> :
          !data?.results.length ? (
            <EmptyState title="No expenses found" text={q || category || from || to ? 'Nothing matches these filters.' : 'Record an expense to see it here.'} />
          ) : (
            <>
              <div className="table-wrap">
                <table className="table">
                  <thead><tr><th>Date</th><th>Paid to</th><th>Category</th><th>Method</th><th>Status</th><th className="num">Amount</th><th className="actions">Actions</th></tr></thead>
                  <tbody>
                    {data.results.map((x) => (
                      <tr key={x.id}>
                        <td className="strong">{formatDate(x.date)}</td>
                        <td><span className="strong">{x.payee}</span>{x.reference && <small className="exp-sub">{x.reference}</small>}</td>
                        <td className="muted">{x.category_label}</td>
                        <td><span className="badge plain">{METHOD_LABEL[x.method] ?? x.method}</span></td>
                        <td><span className="badge plain" title={x.reversal_reason ?? ''}>{x.status === 'reversed' ? 'Reversed' : 'Confirmed'}</span></td>
                        <td className="num">{formatMoney(x.amount)}</td>
                        <td className="actions">
                          {x.status !== 'reversed' && can('expenses.reverse') && (
                            <button className="icon-btn" onClick={() => setReversing(x)} aria-label="Reverse expense"><Undo2 size={16} /></button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={page} count={data.count} pageSize={PAGE_SIZE} onChange={setPage} />
            </>
          )}
      </div>

      {adding && <ExpenseForm categories={cats.data ?? []} onClose={() => setAdding(false)} onSaved={() => { setAdding(false); refresh(); }} />}
      {reversing && <ReverseModal expense={reversing} onClose={() => setReversing(null)} onDone={() => { setReversing(null); refresh(); }} />}
    </div>
  );
}

async function downloadExpenses(search: string, category: string, from: string, to: string) {
  const res = await api.get('/reports/export/expenses/', {
    params: { file: 'xlsx', search: search || undefined, category: category || undefined, date_from: from || undefined, date_to: to || undefined },
    responseType: 'blob',
  });
  const url = URL.createObjectURL(res.data as Blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'expenses.xlsx';
  a.click();
  URL.revokeObjectURL(url);
}

function ExpenseForm({ categories, onClose, onSaved }: { categories: { value: string; label: string }[]; onClose: () => void; onSaved: () => void }) {
  const key = useRef(crypto.randomUUID()); // one key per opened form: a retry can never post twice
  const [f, setF] = useState({ category: 'other', amount: '', method: 'cash' as 'cash' | 'upi', payee: '', date: todayISO(), time: '', reference: '', description: '' });
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [apiErr, setApiErr] = useState('');
  const [dup, setDup] = useState(false);
  const [saving, setSaving] = useState(false);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => {
    setF((p) => ({ ...p, [k]: e.target.value }));
    setErrs((x) => ({ ...x, [k]: '' }));
    setDup(false);
  };

  async function submit(e: { preventDefault: () => void }, confirmDuplicate = false) {
    e.preventDefault();
    const v: Record<string, string> = {};
    if (f.payee.trim().length < 2) v.payee = 'Enter who was paid.';
    if (!/^\d+(\.\d{1,2})?$/.test(f.amount.trim()) || Number(f.amount) <= 0) v.amount = 'Enter an amount greater than zero (up to 2 decimals).';
    if (!f.date) v.date = 'Choose the date.';
    else if (f.date > todayISO()) v.date = 'Date cannot be in the future.';
    if (f.method === 'upi' && !f.reference.trim()) v.reference = 'Enter the UPI transaction reference.';
    setErrs(v);
    if (Object.keys(v).length) return;
    setSaving(true);
    setApiErr('');
    try {
      await expensesApi.create({
        category: f.category, amount: f.amount.trim(), method: f.method, payee: f.payee.trim(), date: f.date,
        time: f.time || undefined, reference: f.reference.trim() || undefined, description: f.description.trim() || undefined,
        confirm_duplicate: confirmDuplicate || undefined,
      }, key.current);
      onSaved();
    } catch (err) {
      if (isDuplicateSuspected(err)) {
        setDup(true);
        setApiErr('An identical expense was just recorded. Save again only if this is a separate payment.');
        key.current = crypto.randomUUID();
      } else {
        setErrs((x) => ({ ...x, ...fieldErrors(err) }));
        setApiErr(errorMessage(err));
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal open title="Record expense" wide onClose={onClose}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button>
        {dup ? <Button type="button" loading={saving} onClick={(e) => void submit(e, true)}>Yes, record again</Button>
             : <Button type="submit" form="exp-form" loading={saving}>Save expense</Button>}</>}>
      <form id="exp-form" onSubmit={(e: FormEvent) => void submit(e)} noValidate>
        {apiErr && <div className="alert error" role="alert" style={{ marginBottom: 16 }}>{apiErr}</div>}
        <div className="form-grid">
          <Input wrapperClassName="span-2" label="Paid to" required value={f.payee} onChange={set('payee')} error={errs.payee} placeholder="Person or business" />
          <Select label="Category" value={f.category} onChange={set('category')} error={errs.category}>
            {categories.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
          </Select>
          <Input label="Amount" required inputMode="decimal" value={f.amount} onChange={set('amount')} error={errs.amount} hint="Must not exceed the available balance." />
          <Select label="Paid by" value={f.method} onChange={set('method')} error={errs.method}>
            {METHODS.map((m) => <option key={m} value={m}>{METHOD_LABEL[m]}</option>)}
          </Select>
          <Input label={f.method === 'upi' ? 'UPI reference' : 'Bill / voucher no.'} required={f.method === 'upi'} value={f.reference} onChange={set('reference')} error={errs.reference} placeholder={f.method === 'upi' ? 'UTR / transaction ID' : 'Optional'} />
          <Input label="Date" required type="date" max={todayISO()} value={f.date} onChange={set('date')} error={errs.date} />
          <Input label="Time" type="time" value={f.time} onChange={set('time')} error={errs.time} hint="Optional" />
          <TextArea wrapperClassName="span-2" label="Description" rows={3} value={f.description} onChange={set('description')} error={errs.description} placeholder="What was this for?" />
        </div>
      </form>
    </Modal>
  );
}

function ReverseModal({ expense: x, onClose, onDone }: { expense: Expense; onClose: () => void; onDone: () => void }) {
  const [reason, setReason] = useState('');
  const [err, setErr] = useState('');
  const [saving, setSaving] = useState(false);
  async function go() {
    if (reason.trim().length < 5) return setErr('Give a reason of at least 5 characters.');
    setSaving(true);
    setErr('');
    try {
      await expensesApi.reverse(x.id, reason.trim());
      onDone();
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setSaving(false);
    }
  }
  return (
    <Modal open title="Reverse expense" onClose={onClose}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button loading={saving} onClick={() => void go()}>Reverse expense</Button></>}>
      <p>Reverse <b>{formatMoney(x.amount)}</b> paid to <b>{x.payee}</b>? The entry stays in the history marked reversed, and the amount returns to the available balance. This is written to the audit log.</p>
      {err && <div className="alert error" role="alert">{err}</div>}
      <TextArea label="Reason" required rows={3} value={reason} onChange={(e) => setReason(e.target.value)} />
    </Modal>
  );
}
