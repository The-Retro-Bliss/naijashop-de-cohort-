SELECT COUNT(*)
FROM orders;

-- SECURITY
-- Read-only analyst role
CREATE ROLE naijastore_analyst WITH LOGIN PASSWORD 'analyst_readonly';
GRANT CONNECT ON DATABASE naijastores TO naijastore_analyst;
GRANT USAGE ON SCHEMA public TO naijastore_analyst;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO naijastore_analyst;

-- Ensure any NEW tables created later also default to read-only for this role
ALTER DEFAULT PRIVILEGES IN SCHEMA public
GRANT SELECT ON TABLES TO naijastore_analyst;

-- Checking our security
SELECT rolname, rolcanlogin
FROM pg_roles
WHERE rolname = 'naijastore_analyst';

-- Change the password
ALTER ROLE naijastore_analyst
WITH PASSWORD 'analyst_readonly_1';