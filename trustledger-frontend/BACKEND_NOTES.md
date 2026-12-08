# TRUSTLEDGER frontend - backend contract & open items

I could not inspect your Django project, so **no endpoint was verified against it**. Every path lives in
`ENDPOINTS` in `src/services/api.ts`; align that one object with your real routes. Nothing else needs to change.

## Endpoints the UI calls (assumed, DRF conventions)
| Purpose | Method + path | Notes |
|---|---|---|
| Login | `POST /auth/token/` `{username,password}` -> `{access,refresh}` | simplejwt style. Preserve your existing path/shape if different |
| Refresh | `POST /auth/token/refresh/` | used automatically on 401 |
| Current user | `GET /auth/me/` | optional; falls back to the username typed at login |
| Members | `GET/POST /members/`, `GET/PATCH /members/:id/` | `?search=` (name/phone), `?page=`, `?page_size=`, `?ordering=`. Fields: `name, phone, email, address, status('active'/'inactive'), joined_on, total_paid` |
| Payments | `GET/POST /payments/` | `?member=`, `?search=`, `?method=`, `?date_from=`, `?date_to=`, `?ordering=`. Fields: `member, member_name, amount, date, method(cash/upi/bank_transfer/cheque/other), reference, description` |
| Donations | `GET/POST /donations/` | `?search=`, `?date_from=`, `?date_to=`. Fields: `donor_name, donor_phone, amount, date, purpose` |
| Audit logs | `GET /audit-logs/` | `?search=`, `?action=`. Fields: `timestamp, actor, action, entity_type, entity_id, description` |
| Summary | `GET /reports/summary/` | `?date_from=&date_to=` -> `{total_members,total_payments,total_donations,monthly:[{month,payments,donations}]}` |
| Member-wise | `GET /reports/member-wise/` | -> `[{member_id,member_name,phone,payment_count,total_paid}]` |

* Lists may be DRF-paginated or plain arrays (both handled).
* Page size is fixed at 10 on the client (`PAGE_SIZE`); enable `page_size_query_param = 'page_size'` on your paginator.
* Payments/donations UI is **create + read only**. No edit/delete controls exist for payment history.

## Backend work still needed (UI is built, clearly marked "Needs backend")
1. `/reports/summary/` and `/reports/member-wise/` aggregates (Dashboard + Reports depend on them; they show an error state until present).
2. Contact form endpoint -> set `VITE_CONTACT_ENDPOINT`. Until set, the form is disabled and says so (never fakes a send).
3. Login events written to the audit log (`action=login`) for Security > Login activity.
4. MFA, in-app password change, profile update, organization settings endpoints.
5. `total_paid` on the members list for the "Total paid" column (otherwise shows "-").
6. CORS: allow your frontend origin in Django (`django-cors-headers`).
