-- Local only. The postgres image runs this once, as the superuser, on an empty database.
-- A managed database gets the same extension and role from its operator before migrations run.
CREATE EXTENSION IF NOT EXISTS vector;

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'support_copilot_reader') THEN
    CREATE ROLE support_copilot_reader NOLOGIN;
  END IF;
END
$$;

-- The worker switches to this role with SET LOCAL ROLE before running model-written SQL.
GRANT support_copilot_reader TO CURRENT_USER;
