import { useEffect } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Download, Mail, MapPin, Phone, Printer, CalendarDays } from 'lucide-react';
import { Button, LinkButton } from '../../components/common/Button';
import { Loader } from '../../components/common/Loader';
import { EmptyState, ErrorState } from '../../components/common/EmptyState';
import { StatusBadge } from '../../components/common/StatusBadge';
import { useFetch } from '../../hooks/useFetch';
import { membersApi, paymentsApi } from '../../services/api';
import { METHOD_LABEL, formatDate, formatMoney, initials, toNumber } from '../../utils/format';
import { downloadCsv } from '../../utils/csv';
import '../../styles/member-details.css';

export default function MemberDetails() {
  const { id = '' } = useParams();
  const member = useFetch(() => membersApi.get(id), [id]);
  const pays = useFetch(() => paymentsApi.forMember(id), [id]);

  useEffect(() => {
    document.title = `${member.data?.name ?? 'Member'} - TRUSTLEDGER`;
  }, [member.data]);

  const rows = pays.data?.results ?? [];
  // All totals come from the server (computed by the database) - never summed in the browser.
  const sum = useFetch(() => membersApi.summary(id), [id]);
  const total = sum.data?.all_time.total_contribution ?? 0;
  const breakdown = (sum.data?.breakdown ?? []).map((b) => ({ method: b.method, amount: b.total, pct: 0 }));

  if (member.loading) return <Loader variant="page" label="Loading member..." />;
  if (member.error || !member.data) {
    return (
      <div className="md">
        <Link to="/admin/members" className="md-back"><ArrowLeft size={16} />Back to members</Link>
        <div className="card"><ErrorState message={member.error ?? 'Member not found.'} onRetry={member.reload} /></div>
      </div>
    );
  }
  const m = member.data;
  const exportCsv = () =>
    downloadCsv(`statement-${m.name.replace(/\s+/g, '-').toLowerCase()}.csv`,
      ['Date', 'Amount', 'Method', 'Reference', 'Description'],
      rows.map((p) => [p.date, toNumber(p.amount), METHOD_LABEL[p.method] ?? p.method, p.reference, p.description]));

  return (
    <div className="md">
      <Link to="/admin/members" className="md-back"><ArrowLeft size={16} />Back to members</Link>

      <section className="md-profile card statement-print">
        <div className="md-cover" aria-hidden />
        <div className="md-profile-body">
          <span className="md-avatar">{initials(m.name)}</span>
          <div className="md-id">
            <h1>{m.name}</h1>
            <StatusBadge status={m.status} />
          </div>
          <div className="md-actions">
            <Button variant="outline" size="sm" icon={<Download size={15} />} onClick={exportCsv} disabled={!rows.length}>Export CSV</Button>
            <Button variant="outline" size="sm" icon={<Printer size={15} />} onClick={() => window.print()}>Print</Button>
            <LinkButton to="/admin/payments" size="sm">Record payment</LinkButton>
          </div>
        </div>
        <dl className="md-info">
          <div><dt><Phone size={15} />Phone</dt><dd>{m.phone || '-'}</dd></div>
          <div><dt><Mail size={15} />Member ID</dt><dd>{m.member_id || '-'}</dd></div>
          <div><dt><MapPin size={15} />Address</dt><dd>{m.address || '-'}</dd></div>
          <div><dt><CalendarDays size={15} />Joined</dt><dd>{formatDate(m.joined_on ?? m.created_at)}</dd></div>
        </dl>

        <div className="md-summary">
          <div className="md-total">
            <span>Total amount paid</span>
            <strong>{sum.loading ? '...' : formatMoney(total)}</strong>
            <small>{sum.data?.all_time.txn_count ?? rows.length} payment(s)</small>
            {sum.data?.all_time.target_amount && <small> Target {formatMoney(sum.data.all_time.target_amount)} · Remaining {formatMoney(sum.data.all_time.remaining_balance ?? 0)}{Number(sum.data.all_time.overpaid_amount) > 0 && ` · Overpaid ${formatMoney(sum.data.all_time.overpaid_amount ?? 0)}`}</small>}
          </div>
          <div className="md-break">
            <span>Payment breakdown</span>
            {breakdown.length === 0 ? <small>No payments yet.</small> : breakdown.map((b) => (
              <div className="md-bar" key={b.method}>
                <label>{METHOD_LABEL[b.method] ?? b.method}<b>{formatMoney(b.amount)}</b></label>
                
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="card md-history statement-print">
        <div className="card-head"><h3>Transaction history</h3><span className="page-note">Newest first. Records are read-only.</span></div>
        {pays.loading ? <Loader /> : pays.error ? <ErrorState message={pays.error} onRetry={pays.reload} /> :
          !rows.length ? <EmptyState title="No payments recorded" text="Payments made by this member will be listed here, one row per transaction." /> : (
            <div className="table-wrap">
              <table className="table">
                <thead><tr><th>Date</th><th>Method</th><th>Reference</th><th>Description</th><th className="num">Amount</th></tr></thead>
                <tbody>
                  {rows.map((p) => (
                    <tr key={p.id}>
                      <td className="strong">{formatDate(p.date)}</td>
                      <td><span className="badge plain">{METHOD_LABEL[p.method] ?? p.method}</span></td>
                      <td className="muted">{p.reference || '-'}</td>
                      <td className="muted">{p.description || '-'}</td>
                      <td className="num">{formatMoney(p.amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        {pays.data && pays.data.count > rows.length && (
          <p className="page-note md-trunc">Showing the most recent {rows.length} of {pays.data.count} payments.</p>
        )}
      </section>
    </div>
  );
}
