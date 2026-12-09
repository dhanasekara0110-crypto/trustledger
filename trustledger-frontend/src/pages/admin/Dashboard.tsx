import { useEffect, useMemo } from "react";
import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  ArrowUpRight,
  BarChart3,
  HeartHandshake,
  Landmark,
  Receipt,
  UserPlus,
  Users,
  Wallet,
} from "lucide-react";

import { LinkButton } from "../../components/common/Button";
import { Loader } from "../../components/common/Loader";
import { EmptyState, ErrorState } from "../../components/common/EmptyState";
import { StatusBadge } from "../../components/common/StatusBadge";

import { useFetch } from "../../hooks/useFetch";

import {
  auditApi,
  membersApi,
  paymentsApi,
  reportsApi,
} from "../../services/api";

import {
  formatCompact,
  formatDate,
  formatDateTime,
  formatMoney,
  initials,
  toNumber,
} from "../../utils/format";

import "../../styles/dashboard.css";

export default function Dashboard() {
  useEffect(() => {
    document.title = "Dashboard - TRUSTLEDGER";
  }, []);

  // Dashboard API calls
  const summary = useFetch(() => reportsApi.summary(), []);

  const payments = useFetch(
    () => paymentsApi.list({ ordering: "-date", page_size: 5 }),
    [],
  );

  const members = useFetch(
    () => membersApi.list({ ordering: "-id", page_size: 5 }),
    [],
  );

  const audit = useFetch(() => auditApi.list({ page_size: 6 }), []);

  // Monthly collection and cumulative balance
  const monthly = useMemo(() => {
    let runningBalance = 0;

    return (summary.data?.monthly ?? []).map((m) => {
      const paymentAmount = toNumber(m.payments);
      const donationAmount = toNumber(m.donations);
      const expenseAmount = toNumber(m.expenses ?? 0);

      // Expenses are subtracted from total collections
      runningBalance += paymentAmount + donationAmount - expenseAmount;

      return {
        month: m.month,
        Payments: paymentAmount,
        Donations: donationAmount,
        Expenses: expenseAmount,
        Cumulative: runningBalance,
      };
    });
  }, [summary.data]);

  // Dashboard summary values
  const totalMembers = summary.data?.total_members ?? members.data?.count;

  const totalPayments = summary.data?.total_payments ?? 0;

  const totalDonations = summary.data?.total_donations ?? 0;

  const totalExpenses = summary.data?.total_expenses ?? 0;

  // Available balance supports both numeric and Split API formats
  const availableBalance =
    summary.data?.available_balance?.total ??
    summary.data?.net_balance ??
    toNumber(totalPayments) +
      toNumber(totalDonations) -
      toNumber(totalExpenses);

  const unavailable = summary.error ? "Unavailable" : undefined;

  return (
    <div className="dash">
      {/* Dashboard Header */}
      <div className="ap-head">
        <div>
          <h1>Dashboard</h1>
          <p>A live view of your community&apos;s members and collections.</p>
        </div>

        <div className="ap-actions">
          <LinkButton
            to="/admin/payments"
            variant="primary"
            icon={<Wallet size={17} />}
          >
            Record payment
          </LinkButton>
        </div>
      </div>

      {/* Dashboard Statistics */}
      <section className="d-stats" aria-label="Key totals">
        {/* Total Payments */}
        <article className="d-stat hero">
          <span className="d-stat-icon">
            <Wallet size={22} />
          </span>

          <p>Total payments collected</p>

          <strong>
            {summary.loading
              ? "..."
              : (unavailable ?? formatMoney(totalPayments))}
          </strong>
        </article>

        {/* Total Members */}
        <article className="d-stat">
          <span className="d-stat-icon">
            <Users size={22} />
          </span>

          <p>Registered members</p>

          <strong>
            {summary.loading && members.loading
              ? "..."
              : (totalMembers ?? "Unavailable")}
          </strong>
        </article>

        {/* Total Donations */}
        <article className="d-stat">
          <span className="d-stat-icon gold">
            <HeartHandshake size={22} />
          </span>

          <p>Total donations</p>

          <strong>
            {summary.loading
              ? "..."
              : (unavailable ?? formatMoney(totalDonations))}
          </strong>
        </article>

        {/* Total Expenses */}
        <article className="d-stat">
          <span className="d-stat-icon">
            <Receipt size={22} />
          </span>

          <p>Total expenses</p>

          <strong>
            {summary.loading
              ? "..."
              : (unavailable ?? formatMoney(totalExpenses))}
          </strong>
        </article>

        {/* Available Balance */}
        <article className="d-stat">
          <span className="d-stat-icon gold">
            <Landmark size={22} />
          </span>

          <p>Available balance</p>

          <strong>
            {summary.loading
              ? "..."
              : (unavailable ?? formatMoney(availableBalance))}
          </strong>
        </article>
      </section>

      {summary.error && (
        <div className="alert info d-note">
          Totals unavailable: {summary.error}
        </div>
      )}

      {/* Charts */}
      <section className="d-charts">
        {/* Cumulative Balance Chart */}
        <div className="card d-chart">
          <div className="card-head">
            <h3>Collection trend</h3>

            <span className="page-note">
              Cumulative balance: payments + donations - expenses
            </span>
          </div>

          <div className="d-chart-body">
            {summary.loading ? (
              <Loader />
            ) : monthly.length === 0 ? (
              <EmptyState
                title="No monthly data yet"
                text="The trend appears once collections are recorded."
              />
            ) : (
              <ResponsiveContainer width="100%" height={280}>
                <AreaChart
                  data={monthly}
                  margin={{
                    top: 10,
                    right: 10,
                    left: 0,
                    bottom: 0,
                  }}
                >
                  <defs>
                    <linearGradient id="trend" x1="0" y1="0" x2="0" y2="1">
                      <stop
                        offset="0%"
                        stopColor="#159A75"
                        stopOpacity={0.35}
                      />

                      <stop offset="100%" stopColor="#159A75" stopOpacity={0} />
                    </linearGradient>
                  </defs>

                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="rgba(31,42,46,0.1)"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="month"
                    tick={{
                      fontSize: 12,
                      fill: "#5d6c79",
                    }}
                    axisLine={false}
                    tickLine={false}
                  />

                  <YAxis
                    tickFormatter={(v: number) => formatCompact(v)}
                    tick={{
                      fontSize: 12,
                      fill: "#5d6c79",
                    }}
                    axisLine={false}
                    tickLine={false}
                    width={48}
                  />

                  <Tooltip formatter={(v) => formatMoney(v as number)} />

                  <Area
                    type="monotone"
                    dataKey="Cumulative"
                    name="Available balance"
                    stroke="#159A75"
                    strokeWidth={3}
                    fill="url(#trend)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Monthly Collection Bar Chart */}
        <div className="card d-chart">
          <div className="card-head">
            <h3>Monthly collection</h3>
          </div>

          <div className="d-chart-body">
            {summary.loading ? (
              <Loader />
            ) : monthly.length === 0 ? (
              <EmptyState
                title="Nothing to chart"
                text="Monthly bars show payments, donations and expenses side by side."
              />
            ) : (
              <ResponsiveContainer width="100%" height={280}>
                <BarChart
                  data={monthly}
                  margin={{
                    top: 10,
                    right: 10,
                    left: 0,
                    bottom: 0,
                  }}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="rgba(31,42,46,0.1)"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="month"
                    tick={{
                      fontSize: 12,
                      fill: "#5d6c79",
                    }}
                    axisLine={false}
                    tickLine={false}
                  />

                  <YAxis
                    tickFormatter={(v: number) => formatCompact(v)}
                    tick={{
                      fontSize: 12,
                      fill: "#5d6c79",
                    }}
                    axisLine={false}
                    tickLine={false}
                    width={48}
                  />

                  <Tooltip
                    formatter={(v) => formatMoney(v as number)}
                    cursor={{
                      fill: "rgba(20,43,69,0.05)",
                    }}
                  />

                  <Legend iconType="circle" />

                  <Bar
                    dataKey="Payments"
                    fill="#159A75"
                    radius={[8, 8, 0, 0]}
                  />

                  <Bar
                    dataKey="Donations"
                    fill="#E6B85C"
                    radius={[8, 8, 0, 0]}
                  />

                  <Bar
                    dataKey="Expenses"
                    fill="#B03A26"
                    radius={[8, 8, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </section>

      {/* Recent Transactions and Members */}
      <section className="d-lists">
        {/* Recent Transactions */}
        <div className="card d-list wide">
          <div className="card-head">
            <h3>Recent transactions</h3>

            <Link className="d-more" to="/admin/payments">
              View all <ArrowUpRight size={15} />
            </Link>
          </div>

          {payments.loading ? (
            <Loader />
          ) : payments.error ? (
            <ErrorState message={payments.error} onRetry={payments.reload} />
          ) : !payments.data?.results.length ? (
            <EmptyState
              title="No payments yet"
              text="Recorded payments will appear here."
            />
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>Member</th>
                    <th>Date</th>
                    <th className="num">Amount</th>
                  </tr>
                </thead>

                <tbody>
                  {payments.data.results.map((p) => (
                    <tr key={p.id}>
                      <td className="strong">
                        {p.member_name ?? `Member #${p.member}`}
                      </td>

                      <td className="muted">{formatDate(p.date)}</td>

                      <td className="num">{formatMoney(p.amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Recent Members */}
        <div className="card d-list">
          <div className="card-head">
            <h3>Recent members</h3>

            <Link className="d-more" to="/admin/members">
              View all <ArrowUpRight size={15} />
            </Link>
          </div>

          {members.loading ? (
            <Loader />
          ) : members.error ? (
            <ErrorState message={members.error} onRetry={members.reload} />
          ) : !members.data?.results.length ? (
            <EmptyState
              title="No members yet"
              text="Register your first member to begin."
            />
          ) : (
            <ul className="d-members">
              {members.data.results.map((m) => (
                <li key={m.id}>
                  <Link to={`/admin/members/${m.id}`}>
                    <span className="d-av">{initials(m.name)}</span>

                    <span>
                      <strong>{m.name}</strong>
                      <small>{m.phone}</small>
                    </span>

                    <StatusBadge status={m.status} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      {/* Bottom Section */}
      <section className="d-bottom">
        {/* Quick Actions */}
        <div className="card d-actions">
          <div className="card-head">
            <h3>Quick actions</h3>
          </div>

          <div className="d-action-grid">
            <Link to="/admin/members">
              <UserPlus size={20} />
              Add member
            </Link>

            <Link to="/admin/payments">
              <Wallet size={20} />
              Record payment
            </Link>

            <Link to="/admin/donations">
              <HeartHandshake size={20} />
              Record donation
            </Link>

            <Link to="/admin/expenses">
              <Receipt size={20} />
              Record expense
            </Link>

            <Link to="/admin/reports">
              <BarChart3 size={20} />
              View reports
            </Link>
          </div>
        </div>

        {/* Recent Activity */}
        <div className="card d-activity">
          <div className="card-head">
            <h3>Recent activity</h3>

            <Link className="d-more" to="/admin/audit-logs">
              Audit logs <ArrowUpRight size={15} />
            </Link>
          </div>

          {audit.loading ? (
            <Loader />
          ) : audit.error ? (
            <div className="card-pad">
              <p className="page-note">
                Activity feed unavailable: {audit.error}
              </p>
            </div>
          ) : !audit.data?.results.length ? (
            <EmptyState title="No activity yet" />
          ) : (
            <ol className="d-timeline">
              {audit.data.results.map((a) => (
                <li key={a.id}>
                  <span className="dot" />

                  <div>
                    <strong>
                      {a.description ?? `${a.action} ${a.entity_type ?? ""}`}
                    </strong>

                    <small>
                      {a.actor ?? "System"} &middot;{" "}
                      {formatDateTime(a.timestamp)}
                    </small>
                  </div>
                </li>
              ))}
            </ol>
          )}
        </div>
      </section>
    </div>
  );
}
