# Architecture

## Modules (`apps/`)
core (sequences, crypto, immutability, permissions, errors) · accounts (User, roles, JWT, MFA) · audit ·
members · payments · donations · notifications (SMS) · reports (summary, period, export) · backups.

## Money rules
- `DecimalField(max_digits=14, decimal_places=2)` everywhere; amounts accepted as strings; no floats.
- Every payment is an independent row. There are no fixed installments.
- Optional `target_amount`: `remaining_balance = max(target - paid, 0)`, `overpaid_amount = max(paid - target, 0)`;
  both `null` when no target.
- Payment/Donation rows are never deleted. Mistakes: **reverse** (status → reversed + `PaymentReversal` row with reason)
  or **correct** (reverse + new linked payment, one transaction).
- Member/donor totals are denormalised for speed, updated under a row lock in the same transaction, and
  verifiable via `verify_totals`.

## Duplicate protection
1. `Idempotency-Key` header: same key + same body returns the original (200); same key + different body → 409.
2. Same member + amount + method within 60 s → 409 `duplicate_suspected` unless `confirm_duplicate=true`.
3. Partial unique constraint on confirmed UPI references (case-insensitive).
4. Member row is locked first, so parallel requests serialise.

## Append-only
Python layer: `AppendOnlyModel` / `FinancialQuerySet` raise `ImmutableRecordError` on update/delete.
Database layer: triggers installed by a `post_migrate` hook (PostgreSQL only) reject UPDATE/DELETE on audit
and login-log rows and any change to financial columns. `deploy/sql/roles.sql` additionally revokes
UPDATE/DELETE from the app DB role.

## Auth
JWT access (15 min). Refresh (12 h, rotating, blacklisted): HttpOnly cookie for web (`X-TL-Client: web`),
JSON body for native clients. TOTP MFA (secret Fernet-encrypted, replay-protected). Lockout after 5 failures
(HTTP 423). Scoped throttles on login, MFA, reset, contact. Password reset never reveals whether an email exists.

## RBAC (deny by default)
Roles: super_admin, administrator, payment_manager, records_manager, viewer. Capability list in
`apps/accounts/roles.py`. Phone/address/notes masked without `members.sensitive`.

## Endpoints (all under /api/)
health/ · contact/ · auth/{token,token/refresh,refresh,logout,me,mfa/*,change-password,password-reset,password-reset/confirm}/ ·
members/ (+ `{id}/summary/`, `{id}/payments/`, `import/`) · payments/ (+ `reverse/`, `correct/`) ·
donors/ · donations/ (+ `reverse/`, `receipt/`) · admins/ (+ `reset-mfa/`, `unlock/`) · audit-logs/ ·
notifications/ (+ `retry/`) · reports/{summary,daily,weekly,monthly,yearly,member-wise,export/<kind>}/ · backups/status/.

## SMS
Queued as a `Notification` row in the same transaction as the payment; the Celery send is scheduled with
`transaction.on_commit`. Failure never affects the payment; a beat sweep retries. Providers: disabled, console, msg91 (untested).

## Scale
Server-side pagination everywhere (PAGE_SIZE 10, max 200); trigram + btree indexes; summary cached 30 s keyed by a version bumped on commit; member-wise report paginated.

## Timezone
Stored UTC, displayed/bucketed Asia/Kolkata.
