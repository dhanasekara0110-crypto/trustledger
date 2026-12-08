import { useEffect } from 'react';
import { ArrowRight, BarChart3, CheckCircle2, HeartHandshake, KeyRound, Receipt, ScrollText, ShieldCheck, Users, Wallet, Eye, Lock } from 'lucide-react';
import { LinkButton } from '../../components/common/Button';
import '../../styles/home.css';

const FEATURES = [
  { icon: Users, title: 'Member registry', text: 'Keep a clean record of every member with contact details, status and a running payment summary.' },
  { icon: Wallet, title: 'Pay any amount, any time', text: 'No fixed instalments and no forced splits. A member pays what they can, when they can.' },
  { icon: Receipt, title: 'One payment, one record', text: 'Every payment is stored as its own transaction with date, method and reference, so nothing is lost in a total.' },
  { icon: HeartHandshake, title: 'Donations kept separate', text: 'Donor gifts live in their own ledger and never blur into regular member contributions.' },
  { icon: BarChart3, title: 'Reports on demand', text: 'Collection summaries, member-wise statements and date-range reports, exportable to CSV.' },
  { icon: ScrollText, title: 'Audit trail', text: 'See who created or changed which record, and when, so the books can always be checked.' },
];

const STEPS = [
  { n: '01', title: 'Register your members', text: 'Add each member once. Their profile becomes the home for every payment they ever make.' },
  { n: '02', title: 'Record each payment', text: 'Enter the amount, date, method and reference as money arrives. The member\'s history updates instantly.' },
  { n: '03', title: 'Review and report', text: 'Check totals, open any member\'s statement, and export reports for meetings and audits.' },
];

const TAGS = ['Every payment recorded', 'Any amount, any time', 'Traceable history', 'Donations kept separate', 'Audit trail', 'Member-wise statements', 'CSV exports'];

const TRANSPARENCY = [
  'Each contribution is an individual, dated transaction.',
  'A member\'s statement lists every payment they have made.',
  'Donations are reported apart from member contributions.',
  'Changes are written to an audit log with the actor and time.',
];

const SECURITY = [
  { icon: KeyRound, title: 'Token-based sign-in', text: 'Administrators authenticate with JWT; sessions end when you log out.' },
  { icon: Lock, title: 'Admin-only workspace', text: 'Financial pages are behind login. Visitors only ever see the public site.' },
  { icon: Eye, title: 'Visible activity', text: 'Audit logs show record creation and updates with actor and timestamp.' },
  { icon: ShieldCheck, title: 'No silent edits', text: 'The interface offers no way to quietly rewrite or delete payment history.' },
];

export default function Home() {
  useEffect(() => {
    document.title = 'TRUSTLEDGER - Transparent community finance';
  }, []);

  return (
    <div className="home">
      {/* ---------- hero ---------- */}
      <section className="h-hero">
        <div className="h-hero-rings" aria-hidden>
          <span /><span /><span />
        </div>
        <div className="container h-hero-grid">
          <div className="h-hero-copy">
            <span className="h-welcome reveal">Welcome</span>
            <h1 className="reveal d1">Transparent<br />community<br /><em>finance</em></h1>
            <p className="reveal d2">
              TRUSTLEDGER helps villages, associations and organisations record every contribution as its own
              traceable transaction, so members can trust the books.
            </p>
            <div className="h-hero-cta reveal d3">
              <LinkButton to="/login" variant="lime" size="lg" icon={<ArrowRight size={18} />}>Get started</LinkButton>
              <a href="#how" className="btn btn-outline-light btn-lg">Learn more</a>
            </div>
          </div>

          {/* decorative ledger illustration - contains no real or sample figures */}
          <div className="h-ledger reveal d2" aria-hidden>
            <div className="h-ledger-bar"><span /><span /><span /></div>
            {[0, 1, 2, 3].map((i) => (
              <div className="h-ledger-row" key={i} style={{ animationDelay: `${0.5 + i * 0.25}s` }}>
                <span className="h-ledger-ring"><CheckCircle2 size={18} /></span>
                <span className="h-ledger-lines"><i style={{ width: `${70 - i * 9}%` }} /><i /></span>
                <span className="h-ledger-pill" />
              </div>
            ))}
            <div className="h-ledger-foot">Payment recorded &middot; added to member history</div>
          </div>
        </div>
      </section>

      {/* ---------- tag strip (Studiova marquee) ---------- */}
      <section className="h-strip" aria-label="Highlights">
        <div className="marquee">
          <div className="marquee-track">
            {[...TAGS, ...TAGS].map((t, i) => (
              <span className="marquee-tag" key={i} aria-hidden={i >= TAGS.length}>{t}</span>
            ))}
          </div>
        </div>
      </section>

      {/* ---------- features ---------- */}
      <section className="h-features" id="features">
        <div className="container">
          <div className="title center">
            <span className="eyebrow">Features</span>
            <h2>Everything a community ledger needs</h2>
            <p>Built around how contributions really happen: irregular, personal and worth recording properly.</p>
          </div>
          <div className="h-feature-grid">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <article className="h-feature" key={title}>
                <span className="ring-icon"><Icon size={28} /></span>
                <h3>{title}</h3>
                <p>{text}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* ---------- how it works (Poseify pill rows) ---------- */}
      <section className="h-how on-dark" id="how">
        <div className="container">
          <div className="title center">
            <span className="eyebrow">How it works</span>
            <h2>Three steps. No spreadsheets.</h2>
          </div>
          <div className="h-steps">
            {STEPS.map((s, i) => (
              <div className={`h-step ${i % 2 ? 'right' : 'left'}`} key={s.n}>
                <span className="h-step-no"><span>{s.n}</span></span>
                <div>
                  <h3>{s.title}</h3>
                  <p>{s.text}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ---------- transparency ---------- */}
      <section className="h-trans">
        <div className="container h-trans-grid">
          <div>
            <div className="title">
              <span className="eyebrow">Financial transparency</span>
              <h2>Money you can follow</h2>
              <p>Totals are only as trustworthy as the records behind them. TRUSTLEDGER keeps the records, and shows the working.</p>
            </div>
            <ul className="h-checks">
              {TRANSPARENCY.map((t) => (
                <li key={t}><CheckCircle2 size={22} /><span>{t}</span></li>
              ))}
            </ul>
          </div>
          <div className="h-flow" aria-hidden>
            <div className="h-flow-node"><Users size={22} /><b>Member</b></div>
            <span className="h-flow-line" />
            <div className="h-flow-node lime"><Receipt size={22} /><b>Transaction</b></div>
            <span className="h-flow-line" />
            <div className="h-flow-node"><ScrollText size={22} /><b>Audit log</b></div>
          </div>
        </div>
      </section>

      {/* ---------- security ---------- */}
      <section className="h-sec on-dark">
        <div className="container">
          <div className="title center">
            <span className="eyebrow">Security &amp; reliability</span>
            <h2>Careful with other people&apos;s money</h2>
          </div>
          <div className="h-sec-grid">
            {SECURITY.map(({ icon: Icon, title, text }) => (
              <article key={title}>
                <span className="ring-icon sm"><Icon size={22} /></span>
                <h3>{title}</h3>
                <p>{text}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Statistics section intentionally omitted: no verified public data is available. */}

      {/* ---------- CTA ---------- */}
      <section className="h-cta">
        <div className="container h-cta-inner">
          <h2>Ready to keep your records clear?</h2>
          <LinkButton to="/login" variant="outline" size="lg" icon={<ArrowRight size={18} />}>Sign in as administrator</LinkButton>
        </div>
      </section>
    </div>
  );
}
