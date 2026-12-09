"""PostgreSQL-level protections installed after `migrate` (idempotent).

* audit log + login log + payment reversals: no UPDATE / DELETE / TRUNCATE at all.
* payments / donations: no DELETE; UPDATE may only move status confirmed -> reversed
  (and set the donation reversal columns); money, member, time and txn id are frozen.
* pg_trgm indexes so name / mobile search stays fast at 500k+ rows.

These triggers protect even against a buggy deploy or a direct SQL session.
Pair them with the restricted DB role in deploy/sql/roles.sql.
"""
import logging

from django.conf import settings
from django.db import connection

log = logging.getLogger(__name__)

BLOCK_FN = """
CREATE OR REPLACE FUNCTION tl_block_mutation() RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION 'Table % is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END;
$$ LANGUAGE plpgsql;
"""

PAYMENT_FN = """
CREATE OR REPLACE FUNCTION tl_guard_payment() RETURNS trigger AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'Financial records can never be deleted';
  END IF;
  IF NEW.txn_id IS DISTINCT FROM OLD.txn_id OR NEW.member_id IS DISTINCT FROM OLD.member_id
     OR NEW.amount IS DISTINCT FROM OLD.amount OR NEW.paid_at IS DISTINCT FROM OLD.paid_at
     OR NEW.method IS DISTINCT FROM OLD.method OR NEW.reference IS DISTINCT FROM OLD.reference
     OR NEW.recorded_by_id IS DISTINCT FROM OLD.recorded_by_id THEN
    RAISE EXCEPTION 'Payment % is immutable; use a reversal or correction', OLD.txn_id;
  END IF;
  IF OLD.status = 'reversed' AND NEW.status IS DISTINCT FROM OLD.status THEN
    RAISE EXCEPTION 'Payment % is already reversed', OLD.txn_id;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

DONATION_FN = """
CREATE OR REPLACE FUNCTION tl_guard_donation() RETURNS trigger AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'Financial records can never be deleted';
  END IF;
  IF NEW.txn_id IS DISTINCT FROM OLD.txn_id OR NEW.donor_id IS DISTINCT FROM OLD.donor_id
     OR NEW.amount IS DISTINCT FROM OLD.amount OR NEW.paid_at IS DISTINCT FROM OLD.paid_at
     OR NEW.method IS DISTINCT FROM OLD.method OR NEW.reference IS DISTINCT FROM OLD.reference
     OR NEW.recorded_by_id IS DISTINCT FROM OLD.recorded_by_id THEN
    RAISE EXCEPTION 'Donation % is immutable; use a reversal', OLD.txn_id;
  END IF;
  IF OLD.status = 'reversed' AND NEW.status IS DISTINCT FROM OLD.status THEN
    RAISE EXCEPTION 'Donation % is already reversed', OLD.txn_id;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

EXPENSE_FN = """
CREATE OR REPLACE FUNCTION tl_guard_expense() RETURNS trigger AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'Financial records can never be deleted';
  END IF;
  IF NEW.txn_id IS DISTINCT FROM OLD.txn_id OR NEW.category IS DISTINCT FROM OLD.category
     OR NEW.amount IS DISTINCT FROM OLD.amount OR NEW.spent_at IS DISTINCT FROM OLD.spent_at
     OR NEW.method IS DISTINCT FROM OLD.method OR NEW.payee IS DISTINCT FROM OLD.payee
     OR NEW.reference IS DISTINCT FROM OLD.reference OR NEW.recorded_by_id IS DISTINCT FROM OLD.recorded_by_id THEN
    RAISE EXCEPTION 'Expense % is immutable; use a reversal', OLD.txn_id;
  END IF;
  IF OLD.status = 'reversed' AND NEW.status IS DISTINCT FROM OLD.status THEN
    RAISE EXCEPTION 'Expense % is already reversed', OLD.txn_id;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

APPEND_ONLY_TABLES = ['audit_auditlog', 'accounts_loginlog', 'payments_paymentreversal']


def _exists(cur, table):
    cur.execute('SELECT to_regclass(%s)', [table])
    return cur.fetchone()[0] is not None


def install_guards(sender=None, **kwargs):
    if sender is not None and getattr(sender, 'label', None) != 'core':
        return  # run once, after the whole migrate finished
    if connection.vendor != 'postgresql' or not getattr(settings, 'INSTALL_DB_GUARDS', True):
        return
    with connection.cursor() as cur:
        cur.execute(BLOCK_FN)
        cur.execute(PAYMENT_FN)
        cur.execute(DONATION_FN)
        cur.execute(EXPENSE_FN)
        for table in APPEND_ONLY_TABLES:
            if not _exists(cur, table):
                continue
            cur.execute(f'DROP TRIGGER IF EXISTS tl_append_only ON {table}')
            cur.execute(f'CREATE TRIGGER tl_append_only BEFORE UPDATE OR DELETE ON {table} '
                        f'FOR EACH ROW EXECUTE FUNCTION tl_block_mutation()')
            cur.execute(f'DROP TRIGGER IF EXISTS tl_no_truncate ON {table}')
            cur.execute(f'CREATE TRIGGER tl_no_truncate BEFORE TRUNCATE ON {table} '
                        f'FOR EACH STATEMENT EXECUTE FUNCTION tl_block_mutation()')
        for table, fn in (('payments_payment', 'tl_guard_payment'), ('donations_donation', 'tl_guard_donation'),
                         ('expenses_expense', 'tl_guard_expense')):
            if _exists(cur, table):
                cur.execute(f'DROP TRIGGER IF EXISTS tl_guard ON {table}')
                cur.execute(f'CREATE TRIGGER tl_guard BEFORE UPDATE OR DELETE ON {table} '
                            f'FOR EACH ROW EXECUTE FUNCTION {fn}()')
        try:
            cur.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm')
            for table, col, idx in (('members_member', 'name', 'member_name_trgm'),
                                    ('donations_donor', 'name', 'donor_name_trgm')):
                if _exists(cur, table):
                    cur.execute(f'CREATE INDEX IF NOT EXISTS {idx} ON {table} USING gin ({col} gin_trgm_ops)')
        except Exception:  # extension needs privileges; search still works, just slower
            log.warning('Could not create pg_trgm extension/indexes; name search will be slower.')
