-- Checking my privileges
SELECT
	grantee,
	table_name,
	privilege_type
FROM information_schema.role_table_grants
WHERE grantee = 'naijastore_analyst';

-- Trying out our privileges
SELECT COUNT(*)
FROM customers;

-- Can I insert into this database?
INSERT INTO customers
(full_name, signup_date)
VALUES
('test_analyst', NOW());

-- Can I delete items in this database?
DELETE FROM customers
WHERE customer_id = 1;

-- Can I update this database?
UPDATE customers
SET full_name = 'Changed Name'
WHERE customer_id = 1;