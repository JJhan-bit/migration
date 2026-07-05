INSERT INTO users
(username, email, profile, status, created_at)
VALUES
('alice', 'alice@example.com', '普通测试用户', 1, NOW()),
('bob', 'bob@example.com', NULL, 1, NOW()),
('charlie', NULL, '包含 NULL 字段的用户', 0, NOW());

INSERT INTO orders
(user_id, order_no, amount, status, created_at)
VALUES
(1, 'ORD-20260705-001', 299.90, 1, NOW()),
(1, 'ORD-20260705-002', 19.99, 2, NOW()),
(2, 'ORD-20260705-003', 1000.00, 1, NOW());

INSERT INTO order_items
(order_id, product_name, quantity, unit_price, remark, created_at)
VALUES
(1, 'Mechanical Keyboard', 1, 299.90, '正常数据', NOW()),
(2, 'USB Cable', 2, 9.995, NULL, NOW()),
(3, 'Monitor', 2, 500.00, '用于 decimal 校验', NOW());