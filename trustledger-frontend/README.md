# TRUSTLEDGER frontend
React 18 + TypeScript + Vite + React Router + Axios + Lucide + Recharts. Plain CSS, one file per page.

```bash
cp .env.example .env      # set VITE_API_BASE_URL
npm install
npm run build             # tsc --noEmit && vite build
npm run dev
```
See BACKEND_NOTES.md for the API contract and open backend items.

## Design language
Public site = Poseify-inspired dark stage (Josefin Sans caps, ruled titles, ring-masked icons, pill step rows,
drifting footer pattern). Admin = Studiova-inspired light canvas (Manrope, lime #C1FF72 highlight, 24px radii,
hairline borders, big numerals). Brand navy/emerald/gold from the brief ties both together. Tokens: `src/styles/global.css`.

## Backend wiring status
Wired to the TRUSTLEDGER Django backend (`../backend`): login (cookie refresh, MFA step), forgot/reset password,
logout, Payments (member search, cash/UPI, idempotency key, duplicate confirmation, reversal with reason),
Members (member ID, target amount, no email), Member details (server-computed totals).

NOT yet wired (still use the earlier contract and may show errors against the new backend): Dashboard extra stats,
Donations (method/reference/receipt PDF), Reports (pagination, Excel/PDF export), Audit log action filters,
Security page MFA setup and change-password UI, Members CSV/XLSX import, donor details, admin management,
notification log, backup status, PWA manifest/service worker. Nothing here has been type-checked with `tsc`
(dependencies could not be installed); run `npm install && npm run build` first.
