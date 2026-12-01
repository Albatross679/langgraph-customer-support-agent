-- Synthetic store data for local runs and tests. Never run against production.
-- It inserts nothing when any business table already has rows, so it is safe to run again.
-- To start over locally: TRUNCATE orders, products, customers RESTART IDENTITY CASCADE; then run this file.
BEGIN;

CREATE TEMP TABLE seed_allowed ON COMMIT DROP AS
SELECT NOT (
  EXISTS (SELECT 1 FROM customers)
  OR EXISTS (SELECT 1 FROM products)
  OR EXISTS (SELECT 1 FROM orders)
) AS allowed;

INSERT INTO customers (email, name)
SELECT email, name
FROM (VALUES
  (1, 'maya@example.test', 'Maya Chen'),
  (2, 'sam@example.test', 'Sam Rivera'),
  (3, 'lee@example.test', 'Lee Patel')
) AS seed(position, email, name)
WHERE (SELECT allowed FROM seed_allowed)
ORDER BY position;

INSERT INTO products (title, format, sku, price_cents)
SELECT title, format, sku, price_cents
FROM (VALUES
  (1, 'The Last Horizon', '4K UHD', 'TLH-4K', 2999),
  (2, 'The Last Horizon', 'Blu-ray', 'TLH-BR', 1999),
  (3, 'Midnight Archive', 'DVD', 'MNA-DVD', 1299),
  (4, 'Cinema Classics Vol. 1', 'box set', 'CCV1-BOX', 7999),
  (5, 'Solaris Revisited', '4K UHD', 'SOL-4K', 2799)
) AS seed(position, title, format, sku, price_cents)
WHERE (SELECT allowed FROM seed_allowed)
ORDER BY position;

INSERT INTO orders (order_number, customer_id, product_id, quantity, ordered_at, status)
SELECT seed.order_number, c.id, p.id, seed.quantity, now() - seed.age, seed.status
FROM (VALUES
  ('ORD-1001', 'maya@example.test', 'TLH-4K', 1, interval '4 days', 'delivered'),
  ('ORD-1002', 'sam@example.test', 'TLH-BR', 1, interval '8 days', 'shipped'),
  ('ORD-1003', 'lee@example.test', 'MNA-DVD', 2, interval '36 days', 'delivered'),
  ('ORD-1004', 'maya@example.test', 'CCV1-BOX', 1, interval '13 days', 'delivered'),
  ('ORD-1005', 'sam@example.test', 'TLH-4K', 3, interval '18 days', 'delivered'),
  ('ORD-1006', 'lee@example.test', 'SOL-4K', 1, interval '2 days', 'preorder')
) AS seed(order_number, email, sku, quantity, age, status)
JOIN customers c ON c.email = seed.email
JOIN products p ON p.sku = seed.sku
WHERE (SELECT allowed FROM seed_allowed)
ORDER BY seed.order_number;

COMMIT;
