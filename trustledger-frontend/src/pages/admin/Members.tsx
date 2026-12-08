import { useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Eye, Pencil, Phone, Plus, Search, UserPlus } from 'lucide-react';
import { Button } from '../../components/common/Button';
import { Input, Select, TextArea } from '../../components/common/Input';
import { Modal } from '../../components/common/Modal';
import { Loader } from '../../components/common/Loader';
import { EmptyState, ErrorState } from '../../components/common/EmptyState';
import { Pagination } from '../../components/common/Pagination';
import { StatusBadge } from '../../components/common/StatusBadge';
import { useDebounce } from '../../hooks/useDebounce';
import { useFetch } from '../../hooks/useFetch';
import { PAGE_SIZE, errorMessage, fieldErrors, membersApi } from '../../services/api';
import type { Member, MemberStatus } from '../../types';
import { formatMoney, initials } from '../../utils/format';
import '../../styles/members.css';

interface FormState { name: string; phone: string; address: string; target: string; status: MemberStatus }
const blank: FormState = { name: '', phone: '', address: '', target: '', status: 'active' };

export default function Members() {
  const [search, setSearch] = useState('');
  const q = useDebounce(search);
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<Member | 'new' | null>(null);
  const [toast, setToast] = useState('');

  useEffect(() => { document.title = 'Members - TRUSTLEDGER'; }, []);
  useEffect(() => setPage(1), [q]);

  const { data, loading, error, reload } = useFetch(() => membersApi.list({ search: q, page }), [q, page]);

  return (
    <div className="members">
      <div className="ap-head">
        <div>
          <h1>Members</h1>
          <p>Everyone who contributes to your community, with a running payment summary.</p>
        </div>
        <div className="ap-actions">
          <Button icon={<UserPlus size={17} />} onClick={() => setEditing('new')}>Add member</Button>
        </div>
      </div>

      {toast && <div className="alert success mb-toast" role="status">{toast}</div>}

      <div className="card mb-card">
        <div className="mb-toolbar">
          <div className="control mb-search">
            <span className="lead"><Search size={18} /></span>
            <input type="search" placeholder="Search by name or phone number" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search members" />
          </div>
          {data && <span className="page-note">{data.count} member{data.count === 1 ? '' : 's'}</span>}
        </div>

        {loading ? <Loader label="Loading members..." /> : error ? <ErrorState message={error} onRetry={reload} /> :
          !data?.results.length ? (
            <EmptyState
              title={q ? 'No members match your search' : 'No members yet'}
              text={q ? 'Try a different name or phone number.' : 'Add your first member to start recording payments.'}
              action={!q && <Button icon={<Plus size={16} />} onClick={() => setEditing('new')}>Add member</Button>}
            />
          ) : (
            <>
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr><th>Member</th><th>Phone</th><th>Status</th><th className="num">Total paid</th><th className="actions">Actions</th></tr>
                  </thead>
                  <tbody>
                    {data.results.map((m) => (
                      <tr key={m.id}>
                        <td>
                          <div className="mb-person">
                            <span className="mb-av">{initials(m.name)}</span>
                            <div><Link to={`/admin/members/${m.id}`} className="strong">{m.name}</Link>{m.address && <small>{m.address}</small>}</div>
                          </div>
                        </td>
                        <td className="muted"><span className="mb-phone"><Phone size={14} />{m.phone}</span></td>
                        <td><StatusBadge status={m.status} /></td>
                        <td className="num">{m.total_paid === undefined ? '-' : formatMoney(m.total_paid)}</td>
                        <td className="actions">
                          <Link className="icon-btn" to={`/admin/members/${m.id}`} aria-label={`View ${m.name}`}><Eye size={17} /></Link>{' '}
                          <button className="icon-btn" onClick={() => setEditing(m)} aria-label={`Edit ${m.name}`}><Pencil size={16} /></button>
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

      {editing && (
        <MemberForm
          member={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={(msg) => { setEditing(null); setToast(msg); reload(); setTimeout(() => setToast(''), 4000); }}
        />
      )}
    </div>
  );
}

function MemberForm({ member, onClose, onSaved }: { member: Member | null; onClose: () => void; onSaved: (m: string) => void }) {
  const [f, setF] = useState<FormState>(member ? { name: member.name, phone: member.phone, address: member.address ?? '', target: member.target_amount ?? '', status: member.status } : blank);
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [apiErr, setApiErr] = useState('');
  const [saving, setSaving] = useState(false);

  const set = (k: keyof FormState) => (e: { target: { value: string } }) => {
    setF((p) => ({ ...p, [k]: e.target.value }));
    setErrs((x) => ({ ...x, [k]: '' }));
  };

  async function submit(e: FormEvent) {
    e.preventDefault();
    const v: Record<string, string> = {};
    if (f.name.trim().length < 2) v.name = 'Enter the member\'s full name.';
    if (!/^[0-9+()\-\s]{7,16}$/.test(f.phone.trim())) v.phone = 'Enter a valid phone number.';
    if (f.phone.replace(/\D/g, '').slice(-10).length !== 10) v.phone = 'Enter a 10-digit mobile number.';
    if (f.target && !/^\d+(\.\d{1,2})?$/.test(f.target.trim())) v.target = 'Enter a valid amount.';
    setErrs(v);
    if (Object.keys(v).length) return;
    setSaving(true);
    setApiErr('');
    try {
      const body = { name: f.name.trim(), phone: f.phone.trim(), address: f.address.trim() || undefined, target_amount: f.target.trim() || null, status: f.status };
      if (member) await membersApi.update(member.id, body);
      else await membersApi.create(body);
      onSaved(member ? 'Member updated.' : 'Member added.');
    } catch (err) {
      setErrs((x) => ({ ...x, ...fieldErrors(err) }));
      setApiErr(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open
      title={member ? 'Edit member' : 'Add member'}
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="member-form" loading={saving}>{member ? 'Save changes' : 'Add member'}</Button>
        </>
      }
    >
      <form id="member-form" onSubmit={submit} noValidate>
        {apiErr && <div className="alert error" role="alert" style={{ marginBottom: 16 }}>{apiErr}</div>}
        <div className="form-grid">
          <Input wrapperClassName="span-2" label="Full name" required value={f.name} onChange={set('name')} error={errs.name} />
          <Input label="Phone" required value={f.phone} onChange={set('phone')} error={errs.phone} inputMode="tel" />
          <Input label="Target amount (optional)" inputMode="decimal" value={f.target} onChange={set('target')} error={errs.target} hint="Leave empty if the member has no target." />
          <Select label="Status" value={f.status} onChange={set('status')}>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
          </Select>
          <TextArea wrapperClassName="span-2" label="Address" rows={3} value={f.address} onChange={set('address')} error={errs.address} />
        </div>
      </form>
    </Modal>
  );
}
