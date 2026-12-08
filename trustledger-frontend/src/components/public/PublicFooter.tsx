import { Link } from 'react-router-dom';
import { Mail, Phone, MapPin } from 'lucide-react';
import { Logo } from '../common/Logo';
import '../../styles/public-footer.css';

const email = import.meta.env.VITE_CONTACT_EMAIL?.trim();
const phone = import.meta.env.VITE_CONTACT_PHONE?.trim();
const address = import.meta.env.VITE_CONTACT_ADDRESS?.trim();

export function PublicFooter() {
  return (
    <footer className="pfooter">
      <div className="container pfooter-grid">
        <div className="pfooter-brand">
          <Logo />
          <p>Transparent, traceable contribution records for villages, associations and organisations.</p>
        </div>
        <div>
          <h4>Explore</h4>
          <ul>
            <li><Link to="/">Home</Link></li>
            <li><Link to="/about">About</Link></li>
            <li><Link to="/contact">Contact</Link></li>
            <li><Link to="/login">Admin login</Link></li>
          </ul>
        </div>
        {(email || phone || address) && (
          <div>
            <h4>Contact</h4>
            <ul className="pfooter-contact">
              {email && <li><Mail size={16} /><a href={`mailto:${email}`}>{email}</a></li>}
              {phone && <li><Phone size={16} /><a href={`tel:${phone.replace(/\s/g, '')}`}>{phone}</a></li>}
              {address && <li><MapPin size={16} /><span>{address}</span></li>}
            </ul>
          </div>
        )}
      </div>
      <div className="container pfooter-bottom">
        <span>&copy; {new Date().getFullYear()} TRUSTLEDGER. All rights reserved.</span>
        <span>Every payment recorded. Nothing hidden.</span>
      </div>
    </footer>
  );
}
