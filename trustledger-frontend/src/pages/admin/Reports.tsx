import { useEffect, useMemo, useState } from 'react';
import { Download, Printer } from 'lucide-react';
import { Button } from '../../components/common/Button';
import { Loader } from '../../components/common/Loader';
import { EmptyState, ErrorState } from '../../components/common/EmptyState';
import { useFetch } from '../../hooks/useFetch';
import { reportsApi } from '../../services/api';
import { formatDate, formatMoney, toNumber } from '../../utils/format';
import { downloadCsv } from '../../utils/csv';
import '../../styles/reports.css';

export default function Reports() {
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  useEffect(() => { document.title = 'Reports - TRUSTLEDGER'; }, []);

  const summary = useFetch(() => reportsApi.summary({ date_from: from, date_to: to }), [from, to]);
  const members = useFetch(() => reportsApi.memberWise({ date_from: from, date_to: to }), [from, to]);

  const monthly = summary.data?.monthly ?? [];
  const grand = useMemo(() => toNumber(summary.data?.total_payments) + toNumber(summary.data?.total_donations), [summary.data]);
  const range = from || to ? `${from ? formatDate(from) : 'Beginning'} - ${to ? formatDate(to) : 'Today'}` : 'All time';

  const exportMembers = () => members.data && downloadCsv('member-wise-report.csv', ['Member', 'Phone', 'Payments', 'Total paid'],
    members.data.map((r) => [r.member_name, r.phone, r.payment_count, toNumber(r.total_paid)]));
  const exportMonthly = () => downloadCsv('collection-by-month.csv', ['Month', 'Payments', 'Donations'],
    monthly.map((m) => [m.month, toNumber(m.payments), toNumber(m.donations)]));

  return (
    <div className="rep">
      <div className="ap-head">
        <div>
          <h1>Reports</h1>
          <p>Collection summaries, member-wise payments and donations for any date range.</p>
        </div>
        <div className="ap-actions">
          <Button variant="outline" icon={<Printer size={16} />} onClick={() => window.print()}>Print / save as PDF</Button>
        </div>
      </div>

      <div className="card rep-range">
        <div className="rep-range-fields">
          <label>From<input type="date" value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} /></label>
          <label>To<input type="date" value={to} min={from || undefined} onChange={(e) => setTo(e.target.value)} /></label>
          {(from || to) && <Button variant="ghost" size="sm" onClick={() => { setFrom(''); setTo(''); }}>Clear range</Button>}
        </div>
        <span className="badge plain">{range}</span>
      </div>

      <div className="report-print">
        <h2 className="rep-print-title">TRUSTLEDGER report &middot; {range}</h2>

        <section className="rep-kpis">
          {summary.loading ? <Loader /> : summary.error ? <ErrorState message={summary.error} onRetry={summary.reload} /> : (
            <>
              <div><span>Member payments</span><strong>{formatMoney(summary.data?.total_payments)}</strong></div>
              <div className="gold"><span>Donations</span><strong>{formatMoney(summary.data?.total_donations)}</strong></div>
              <div className="total"><span>Combined collection</span><strong>{formatMoney(grand)}</strong></div>
            </>
          )}
        </section>

        <section className="card rep-block">
          <div className="card-head"><h3>Collection summary by month</h3>
            <Button variant="outline" size="sm" icon={<Download size={15} />} onClick={exportMonthly} disabled={!monthly.length}>CSV</Button></div>
          {summary.loading ? <Loader /> : !monthly.length ? <EmptyState title="No collections in this range" /> : (
            <div className="table-wrap"><table className="table">
              <thead><tr><th>Month</th><th className="num">Payments</th><th className="num">Donations</th><th className="num">Total</th></tr></thead>
              <tbody>{monthly.map((m) => (
                <tr key={m.month}><td className="strong">{m.month}</td><td className="num">{formatMoney(m.payments)}</td><td className="num">{formatMoney(m.donations)}</td><td className="num">{formatMoney(toNumber(m.payments) + toNumber(m.donations))}</td></tr>
              ))}</tbody>
            </table></div>
          )}
        </section>

        <section className="card rep-block">
          <div className="card-head"><h3>Member-wise payments</h3>
            <Button variant="outline" size="sm" icon={<Download size={15} />} onClick={exportMembers} disabled={!members.data?.length}>CSV</Button></div>
          {members.loading ? <Loader /> : members.error ? <ErrorState message={members.error} onRetry={members.reload} /> :
            !members.data?.length ? <EmptyState title="No member payments in this range" /> : (
              <div className="table-wrap"><table className="table">
                <thead><tr><th>Member</th><th>Phone</th><th className="num">Payments</th><th className="num">Total paid</th></tr></thead>
                <tbody>{members.data.map((r) => (
                  <tr key={r.member_id}><td className="strong">{r.member_name}</td><td className="muted">{r.phone || '-'}</td><td className="num">{r.payment_count ?? '-'}</td><td className="num">{formatMoney(r.total_paid)}</td></tr>
                ))}</tbody>
              </table></div>
            )}
        </section>
      </div>
    </div>
  );
}
