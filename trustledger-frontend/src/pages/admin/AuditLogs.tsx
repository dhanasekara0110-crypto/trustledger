import { useEffect, useState } from 'react';
import { Lock, Search } from 'lucide-react';
import { Loader } from '../../components/common/Loader';
import { EmptyState, ErrorState } from '../../components/common/EmptyState';
import { Pagination } from '../../components/common/Pagination';
import { useDebounce } from '../../hooks/useDebounce';
import { useFetch } from '../../hooks/useFetch';
import { PAGE_SIZE, auditApi } from '../../services/api';
import { formatDateTime } from '../../utils/format';
import '../../styles/audit-logs.css';

const ACTIONS = ['create', 'update', 'delete', 'login'];
const tone = (a: string) => (/create|add/i.test(a) ? 'ok' : /delete|remove/i.test(a) ? 'danger' : /update|edit|change/i.test(a) ? 'warn' : '');

export default function AuditLogs() {
  const [search, setSearch] = useState('');
  const q = useDebounce(search);
  const [action, setAction] = useState('');
  const [page, setPage] = useState(1);

  useEffect(() => { document.title = 'Audit logs - TRUSTLEDGER'; }, []);
  useEffect(() => setPage(1), [q, action]);

  const { data, loading, error, reload } = useFetch(() => auditApi.list({ search: q, action, ordering: '-timestamp', page }), [q, action, page]);

  return (
    <div className="aud">
      <div className="ap-head">
        <div>
          <h1>Audit logs</h1>
          <p>Who did what, and when: record creation, updates and financial transaction changes.</p>
        </div>
        <span className="aud-lock"><Lock size={15} />Read-only</span>
      </div>

      <div className="card aud-card">
        <div className="aud-filters">
          <div className="control aud-search">
            <span className="lead"><Search size={18} /></span>
            <input type="search" placeholder="Search actor or description" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search audit logs" />
          </div>
          <select value={action} onChange={(e) => setAction(e.target.value)} aria-label="Filter by action">
            <option value="">All actions</option>
            {ACTIONS.map((a) => <option key={a} value={a}>{a[0].toUpperCase() + a.slice(1)}</option>)}
          </select>
        </div>

        {loading ? <Loader label="Loading audit trail..." /> : error ? <ErrorState message={error} onRetry={reload} /> :
          !data?.results.length ? <EmptyState title="No audit entries" text="Activity will be listed here as records are created or changed." /> : (
            <>
              <ol className="aud-list">
                {data.results.map((a) => (
                  <li key={a.id}>
                    <time>{formatDateTime(a.timestamp)}</time>
                    <span className={`badge ${tone(a.action)}`}>{a.action}</span>
                    <div className="aud-body">
                      <strong>{a.description ?? `${a.action} ${a.entity_type ?? 'record'}`}</strong>
                      <small>
                        {a.entity_type && <>{a.entity_type}{a.entity_id != null && ` #${a.entity_id}`} &middot; </>}
                        by <b>{a.actor ?? 'System'}</b>
                      </small>
                    </div>
                  </li>
                ))}
              </ol>
              <Pagination page={page} count={data.count} pageSize={PAGE_SIZE} onChange={setPage} />
            </>
          )}
      </div>
    </div>
  );
}
