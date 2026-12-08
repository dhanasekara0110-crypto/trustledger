import { useEffect } from 'react';
import { Compass, Eye, HeartHandshake, Landmark, Scale, Sprout, Target, Users2 } from 'lucide-react';
import { LinkButton } from '../../components/common/Button';
import '../../styles/about.css';

const PRINCIPLES = [
  { icon: Eye, title: 'Visible', text: 'Anyone with the right to ask can be shown exactly where a contribution went.' },
  { icon: Scale, title: 'Fair', text: 'Members pay any amount at any time. No imposed instalments, no automatic splitting of a target.' },
  { icon: Landmark, title: 'Accountable', text: 'Records are traceable to a person, a date and an actor in the audit log.' },
];

const BENEFITS = [
  { icon: Sprout, title: 'Village communities', text: 'Festival funds, temple upkeep, water projects and welfare drives, recorded the way they are actually collected.' },
  { icon: Users2, title: 'Associations', text: 'Membership contributions with a clear statement for each member, ready for committee meetings.' },
  { icon: HeartHandshake, title: 'Organisations', text: 'Regular contributions and one-off donations tracked separately, with reports for audits.' },
];

export default function About() {
  useEffect(() => {
    document.title = 'About - TRUSTLEDGER';
  }, []);

  return (
    <div className="about">
      <header className="ab-hero">
        <div className="container">
          <span className="ab-eyebrow reveal">About us</span>
          <h1 className="reveal d1">Built so every contribution can be <em>traced</em></h1>
          <p className="reveal d2">
            TRUSTLEDGER is a financial contribution and record management platform made for village communities,
            associations and organisations.
          </p>
        </div>
      </header>

      <section className="ab-why">
        <div className="container ab-why-grid">
          <div className="title">
            <span className="eyebrow">Why we built it</span>
            <h2>Trust needs a paper trail</h2>
          </div>
          <div className="ab-prose">
            <p>
              Community funds usually run on goodwill, notebooks and memory. That works until someone asks
              &ldquo;how much did I give last year?&rdquo; or &ldquo;where did the money go?&rdquo;.
            </p>
            <p>
              TRUSTLEDGER replaces scattered notes with one clear ledger. Each payment is saved as an individual
              transaction, a member&apos;s history updates the moment it is recorded, and donations stay in their own
              lane.
            </p>
          </div>
        </div>
      </section>

      <section className="ab-mv">
        <div className="container ab-mv-grid">
          <article>
            <span className="ring-icon"><Target size={28} /></span>
            <h3>Mission</h3>
            <p>To give every community a simple, honest way to record what is contributed and to show that record to the people who contributed.</p>
          </article>
          <article>
            <span className="ring-icon"><Compass size={28} /></span>
            <h3>Vision</h3>
            <p>Communities where financial questions are answered with records, not arguments, and where trust is earned by openness.</p>
          </article>
        </div>
      </section>

      <section className="ab-principles on-dark">
        <div className="container">
          <div className="title center">
            <span className="eyebrow">Transparency &amp; accountability</span>
            <h2>Three principles we keep</h2>
          </div>
          <div className="ab-pr-grid">
            {PRINCIPLES.map(({ icon: Icon, title, text }, i) => (
              <article key={title}>
                <span className="ab-pr-no">0{i + 1}</span>
                <span className="ring-icon sm"><Icon size={22} /></span>
                <h3>{title}</h3>
                <p>{text}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="ab-benefits">
        <div className="container">
          <div className="title center">
            <span className="eyebrow">Who it&apos;s for</span>
            <h2>Benefits for the people who use it</h2>
          </div>
          <div className="ab-b-grid">
            {BENEFITS.map(({ icon: Icon, title, text }) => (
              <article key={title}>
                <span className="ring-icon light"><Icon size={26} /></span>
                <h3>{title}</h3>
                <p>{text}</p>
              </article>
            ))}
          </div>
          <div className="ab-cta">
            <LinkButton to="/contact" variant="primary" size="lg">Get in touch</LinkButton>
            <LinkButton to="/login" variant="outline" size="lg">Administrator login</LinkButton>
          </div>
        </div>
      </section>
    </div>
  );
}
