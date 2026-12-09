-- Run once as the DB owner. Gives the app a role that cannot drop/alter schema.
-- Migrations run with the owner role; the running app uses trustledger_app.
CREATE ROLE trustledger_app LOGIN PASSWORD 'CHANGE-ME';
GRANT CONNECT ON DATABASE trustledger TO trustledger_app;
GRANT USAGE ON SCHEMA public TO trustledger_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO trustledger_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO trustledger_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO trustledger_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO trustledger_app;
-- Append-only tables: the app role can never UPDATE or DELETE them, even if app code is compromised.
-- (Run AFTER migrate; table names assume the default app labels.)
REVOKE UPDATE, DELETE ON audit_auditlog, accounts_loginlog, payments_paymentreversal FROM trustledger_app;
-- Financial tables: no DELETE at all (status columns may still be UPDATEd by the services).
REVOKE DELETE ON payments_payment, donations_donation FROM trustledger_app;

-- Expenses: no DELETE for the app role (status columns may still be UPDATEd by the reversal service).
REVOKE DELETE ON expenses_expense FROM trustledger_app;