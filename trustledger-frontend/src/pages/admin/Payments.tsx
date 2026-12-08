import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Download, Plus, Printer, Receipt, Search, ShieldCheck, Undo2 } from 'lucide-react';
import { Button } from '../../components/common/Button';
import { Input, Select, TextArea } from '../../components/common/Input';
import { Modal } from '../../components/common/Modal';
import { Loader } from '../../components/common/Loader';
import { EmptyState, ErrorState } from '../../components/common/EmptyState';
import { Pagination } from '../../components/common/Pagination';
import { useDebounce } from '../../hooks/useDebounce';
import { useFetch } from '../../hooks/useFetch';
import { PAGE_SIZE, errorMessage, fieldErrors, isDuplicateSuspected, membersApi, paymentsApi } from '../../services/api';
import { useAuth } from '../../hooks/useAuth';
import type { Member } from '../../types';
import type { Payment, PaymentMethod } from '../../types';
import { METHOD_LABEL, formatDate, formatMoney, todayISO, toNumber } from '../../utils/format';
import { downloadCsv } from '../../utils/csv';
import '../../styles/payments.css';

const METHODS: PaymentMethod[] = ['cash', 'upi'];

export default function Payments() {
  const [search, setSearch] = useState('');
  const q = useDebounce(search);
  const [method, setMethod] = useState('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [page, setPage] = useState(1);
  const [recording, setRecording] = useState(false);
  const [receipt, setReceipt] = useState<Payment | null>(null);
  const [reversing, setReversing] = useState<Payment | null>(null);
  const { can } = useAuth();

  useEffect(() => { document.title = 'Payments - TRUSTLEDGER'; }, []);
  useEffect(() => setPage(1), [q, method, from, to]);

  const { data, loading, error, reload } = useFetch(
    () => paymentsApi.list({ search: q, method, date_from: from, date_to: to, ordering: '-date', page }),
    [q, method, from, to, page],
  );

  const exportPage = () =>
    data && downloadCsv('payments.csv', ['Date', 'Member', 'Amount', 'Method', 'Reference', 'Description'],
      data.results.map((p) => [p.date, p.member_name ?? p.member, toNumber(p.amount), METHOD_LABEL[p.method] ?? p.method, p.reference, p.description]));

  return (
    <div className="pay">
      <div className="ap-head">
        <div>
          <h1>Payments</h1>
          <p>Every payment is its own permanent transaction. Members can pay any amount, any time. Mistakes are reversed with a reason, never deleted.</p>
        </div>
        <div className="ap-actions">
          <Button variant="outline" icon={<Download size={16} />} onClick={exportPage} disabled={!data?.results.length}>Export page</Button>
          {can('payments.record') && <Button icon={<Plus size={17} />} onClick={() => setRecording(true)}>Record payment</Button>}
        </div>
      </div>

      <div className="pay-ledger-note"><ShieldCheck size={18} />Payments can be added but not edited or deleted from this screen, so the history stays traceable.</div>

      <div className="card pay-card">
        <div className="pay-filters">
          <div className="control pay-search">
            <span className="lead"><Search size={18} /></span>
            <input type="search" placeholder="Search member or reference" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search payments" />
          </div>
          <select className="pay-select" value={method} onChange={(e) => setMethod(e.target.value)} aria-label="Filter by method">
            <option value="">All methods</option>
            {METHODS.map((m) => <option key={m} value={m}>{METHOD_LABEL[m]}</option>)}
          </select>
          <label className="pay-date">From<input type="date" value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} /></label>
          <label className="pay-date">To<input type="date" value={to} min={from || undefined} onChange={(e) => setTo(e.target.value)} /></label>
          {(q || method || from || to) && <Button variant="ghost" size="sm" onClick={() => { setSearch(''); setMethod(''); setFrom(''); setTo(''); }}>Clear</Button>}
        </div>

        {loading ? <Loader label="Loading transactions..." /> : error ? <ErrorState message={error} onRetry={reload} /> :
          !data?.results.length ? (
            <EmptyState title="No payments found" text={q || method || from || to ? 'No transactions match these filters.' : 'Record the first payment to start the ledger.'}
              action={<Button icon={<Plus size={16} />} onClick={() => setRecording(true)}>Record payment</Button>} />
          ) : (
            <>
              <div className="table-wrap">
                <table className="table">
                  <thead><tr><th>Date</th><th>Member</th><th>Method</th><th>Reference</th><th className="num">Amount</th><th>Status</th><th className="actions">Actions</th></tr></thead>
                  <tbody>
                    {data.results.map((p) => (
                      <tr key={p.id}>
                        <td className="strong">{formatDate(p.date)}</td>
                        <td><Link className="strong" to={`/admin/members/${p.member}`}>{p.member_name ?? `Member #${p.member}`}</Link></td>
                        <td><span className="badge plain">{METHOD_LABEL[p.method] ?? p.method}</span></td>
                        <td className="muted">{p.reference || '-'}</td>
                        <td className="num">{formatMoney(p.amount)}</td>
                        <td>{p.status === 'reversed' ? <span className="badge plain" title={p.reversal_reason ?? ''}>Reversed</span> : <span className="badge plain">Confirmed</span>}</td>
                        <td className="actions">
                          <button className="icon-btn" onClick={() => setReceipt(p)} aria-label="View receipt"><Receipt size={16} /></button>
                          {p.status !== 'reversed' && can('payments.reverse') && <button className="icon-btn" onClick={() => setReversing(p)} aria-label="Reverse payment"><Undo2 size={16} /></button>}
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

      {recording && <RecordPayment onClose={() => setRecording(false)} onSaved={(p) => { setRecording(false); setReceipt(p); reload(); }} />}
      {reversing && <ReverseModal payment={reversing} onClose={() => setReversing(null)} onDone={() => { setReversing(null); reload(); }} />}
      {receipt && <ReceiptModal payment={receipt} onClose={() => setReceipt(null)} />}
    </div>
  );
}

function MemberPicker({ value, onPick, error }: { value: Member | null; onPick: (m: Member | null) => void; error?: string }) {
  const [text, setText] = useState('');
  const q = useDebounce(text);
  const [results, setResults] = useState<Member[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (value || q.trim().length < 2) { setResults([]); return; }
    let alive = true;
    setBusy(true);
    membersApi.list({ search: q.trim(), status: 'active', page_size: 8 })
      .then((r) => alive && setResults(r.results))
      .catch(() => alive && setResults([]))
      .finally(() => alive && setBusy(false));
    return () => { alive = false; };
  }, [q, value]);

  if (value) {
    return (
      <div className="field span-2">
        <label>Member</label>
        <div className="alert" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span><b>{value.name}</b> · {value.member_id ?? `#${value.id}`}</span>
          <Button variant="ghost" size="sm" onClick={() => onPick(null)}>Change</Button>
        </div>
      </div>
    );
  }
  return (
    <div className="span-2">
      <Input label="Member" required placeholder="Type name, mobile or member ID (min 2 characters)" value={text}
        onChange={(e) => setText(e.target.value)} error={error} hint={busy ? 'Searching...' : undefined} autoComplete="off" />
      {results.length > 0 && (
        <ul className="alert" style={{ listStyle: 'none', margin: '4px 0 0', padding: 4 }} role="listbox">
          {results.map((m) => (
            <li key={m.id}><button type="button" className="btn ghost" style={{ width: '100%', textAlign: 'left' }} onClick={() => onPick(m)}>
              {m.name} · {m.member_id ?? `#${m.id}`} · {m.phone}</button></li>
          ))}
        </ul>
      )}
      {!busy && q.trim().length >= 2 && results.length === 0 && <p className="muted">No active member matches.</p>}
    </div>
  );
}

function RecordPayment({ onClose, onSaved }: { onClose: () => void; onSaved: (p: Payment) => void }) {
  // One key per opened form: retries/double-clicks of the same submission can never post twice.
  const key = useRef(crypto.randomUUID());
  const [member, setMember] = useState<Member | null>(null);
  const [f, setF] = useState({ amount: '', date: todayISO(), time: '', method: 'cash' as PaymentMethod, reference: '', description: '' });
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [apiErr, setApiErr] = useState('');
  const [dup, setDup] = useState(false);
  const [saving, setSaving] = useState(false);

  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => {
    setF((p) => ({ ...p, [k]: e.target.value }));
    setErrs((x) => ({ ...x, [k]: '' }));
    setDup(false);
  };

  async function submit(e: FormEvent, confirmDuplicate = false) {
    e.preventDefault();
    const v: Record<string, string> = {};
    if (!member) v.member = 'Select a member.';
    if (!/^\d+(\.\d{1,2})?$/.test(f.amount.trim()) || !(toNumber(f.amount) > 0)) v.amount = 'Enter an amount greater than zero (up to 2 decimals).';
    if (!f.date) v.date = 'Choose the payment date.';
    else if (f.date > todayISO()) v.date = 'Date cannot be in the future.';
    if (f.method === 'upi' && !f.reference.trim()) v.reference = 'Enter the UPI transaction reference.';
    setErrs(v);
    if (Object.keys(v).length || !member) return;
    setSaving(true);
    setApiErr('');
    try {
      const saved = await paymentsApi.create({
        member: member.id, amount: f.amount.trim(), date: f.date, time: f.time || undefined, method: f.method,
        reference: f.reference.trim() || undefined, description: f.description.trim() || undefined,
        confirm_duplicate: confirmDuplicate || undefined,
      }, key.current);
      onSaved({ ...saved, member_name: saved.member_name ?? member.name });
    } catch (err) {
      if (isDuplicateSuspected(err)) {
        setDup(true);
        setApiErr('A payment with the same member, amount and method was just recorded. Save again only if this is a genuinely separate payment.');
        key.current = crypto.randomUUID(); // a confirmed second payment is a new submission
      } else {
        setErrs((x) => ({ ...x, ...fieldErrors(err) }));
        setApiErr(errorMessage(err));
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal open title="Record payment" wide onClose={onClose}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button>
        {dup ? <Button type="button" loading={saving} onClick={(e) => void submit(e, true)}>Yes, record again</Button>
             : <Button type="submit" form="pay-form" loading={saving}>Save payment</Button>}</>}>
      <form id="pay-form" onSubmit={(e) => void submit(e)} noValidate>
        {apiErr && <div className="alert error" role="alert" style={{ marginBottom: 16 }}>{apiErr}</div>}
        <div className="form-grid">
          <MemberPicker value={member} onPick={setMember} error={errs.member} />
          <Input label="Amount" required type="text" inputMode="decimal" placeholder="Any amount" value={f.amount} onChange={set('amount')} error={errs.amount} hint="No fixed instalment - enter what was paid." />
          <Select label="Payment method" value={f.method} onChange={set('method')} error={errs.method}>
            {METHODS.map((m) => <option key={m} value={m}>{METHOD_LABEL[m]}</option>)}
          </Select>
          <Input label="Payment date" required type="date" max={todayISO()} value={f.date} onChange={set('date')} error={errs.date} />
          <Input label="Time" type="time" value={f.time} onChange={set('time')} error={errs.time} hint="Optional" />
          <Input wrapperClassName="span-2" label={f.method === 'upi' ? 'UPI reference' : 'Reference number'} required={f.method === 'upi'} value={f.reference} onChange={set('reference')} error={errs.reference} placeholder={f.method === 'upi' ? 'UTR / transaction ID' : 'Optional'} />
          <TextArea wrapperClassName="span-2" label="Description" rows={3} value={f.description} onChange={set('description')} error={errs.description} placeholder="Optional note" />
        </div>
      </form>
    </Modal>
  );
}

function ReverseModal({ payment: p, onClose, onDone }: { payment: Payment; onClose: () => void; onDone: () => void }) {
  const [reason, setReason] = useState('');
  const [err, setErr] = useState('');
  const [saving, setSaving] = useState(false);
  async function go() {
    if (reason.trim().length < 5) return setErr('Give a reason of at least 5 characters.');
    setSaving(true);
    setErr('');
    try {
      await paymentsApi.reverse(p.id, reason.trim());
      onDone();
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setSaving(false);
    }
  }
  return (
    <Modal open title="Reverse payment" onClose={onClose}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button loading={saving} onClick={() => void go()}>Reverse payment</Button></>}>
      <p>Reverse <b>{formatMoney(p.amount)}</b> from <b>{p.member_name ?? `Member #${p.member}`}</b>? The original entry stays in the history, marked reversed, and the member total is reduced. This is recorded in the audit log.</p>
      {err && <div className="alert error" role="alert">{err}</div>}
      <TextArea label="Reason" required rows={3} value={reason} onChange={(e) => setReason(e.target.value)} />
    </Modal>
  );
}

function ReceiptModal({ payment: p, onClose }: { payment: Payment; onClose: () => void }) {
  return (
    <Modal open title="Payment receipt" onClose={onClose}
      footer={<><Button variant="ghost" onClick={onClose}>Close</Button><Button icon={<Printer size={16} />} onClick={() => window.print()}>Print receipt</Button></>}>
      <div className="receipt receipt-print">
        <div className="receipt-top">
          <b>TRUSTLEDGER</b>
          <span>Payment receipt</span>
        </div>
        <div className="receipt-amount">{formatMoney(p.amount)}</div>
        <dl>
          <div><dt>Received from</dt><dd>{p.member_name ?? `Member #${p.member}`}</dd></div>
          <div><dt>Date</dt><dd>{formatDate(p.date)}</dd></div>
          <div><dt>Method</dt><dd>{METHOD_LABEL[p.method] ?? p.method}</dd></div>
          <div><dt>Reference</dt><dd>{p.reference || '-'}</dd></div>
          <div><dt>Transaction ID</dt><dd>{p.receipt_no ?? `#${p.id}`}</dd></div>
          {p.description && <div><dt>Note</dt><dd>{p.description}</dd></div>}
        </dl>
        <p className="receipt-foot">This is a system-generated record of a payment entry.</p>
      </div>
    </Modal>
  );
}
