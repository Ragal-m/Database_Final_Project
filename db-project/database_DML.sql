USE scent_and_grain;
START TRANSACTION;

SET @account_hash = '$2b$12$Ov/BNxTGKp303hFuvhtuZeX6rF/HOrIXK27f8wjhKzhvRxI7ppB.K';
SET @today = CURRENT_DATE;
INSERT INTO customer (customer_id, full_name, email, password_hash) VALUES
    (1, 'Mona Adel', 'mona@example.com', @account_hash),
    (2, 'Karim Ali', 'karim@example.com', @account_hash),
    (3, 'Salma Amin', 'salma@example.com', @account_hash),
    (4, 'Mahmoud Elragal', 'customer@example.com', @account_hash);
INSERT INTO admin (admin_id, full_name, email, password_hash) VALUES
    (1, 'Mahmoud Elragal', 'admin@example.com', @account_hash);
INSERT INTO category (category_id, category_name) VALUES
    (1, 'Perfumes'), (3, 'Card Holders'), (4, 'Wallets');
INSERT INTO supplier (supplier_id, supplier_name, contact_email, contact_phone) VALUES
    (1, 'Orchid Quay Fragrances', NULL, NULL),
    (2, 'Cedar Loom Leather', NULL, NULL);
INSERT INTO promo_code (promo_code_id, code, discount_percent, starts_at, ends_at) VALUES
    (1, 'TEN', 10, @today - INTERVAL 30 DAY, NULL),
    (2, 'LAUNCH20', 20, @today - INTERVAL 30 DAY, @today - INTERVAL 1 DAY),
    (3, 'WELCOME5', 5, @today - INTERVAL 1 DAY, NULL);

INSERT INTO product
    (product_id, category_id, supplier_id, sku, product_name, audience, description, current_price, stock_quantity, reorder_level)
VALUES
    (1, 1, 1, 'UC-SWY-P', 'Stronger With You Parfum 100 mL', 'Men', 'A deep amber bottle with a rounded cap and a rich parfum finish.', 4500.00, 5, 2),
    (2, 1, 1, 'SG-GUESS-RED', 'GUESS Seductive Red EDT 75 mL', 'Women', 'A vivid red 75 mL eau de toilette for a compact fragrance collection.', 3200.00, 5, 2),
    (3, 3, 2, 'UC-CH-TH', 'Tommy Hilfiger Logo Leather Card Holder', 'Men', 'A flat leather design with front slots for frequently used cards.', 2500.00, 0, 2),
    (4, 4, 2, 'UC-WT-LA', 'Lacoste Foldable Calfskin Wallet', 'Men', 'A folding calfskin wallet with a subtle crocodile emblem.', 3650.00, 2, 2),
    (5, 4, 2, 'UC-WT-CK', 'Calvin Klein Saffiano Leather Slim Bifold Wallet', 'Unisex', 'Textured Saffiano leather in a slim design that folds in two.', 3300.00, 5, 2),
    (6, 1, 1, 'UC-SWY-I', 'Stronger With You Intensely 100 mL', 'Men', 'A warm amber fragrance in a clear bottle with a ringed cap.', 4250.00, 5, 2),
    (7, 1, 1, 'UC-SWY-A', 'Stronger With You Absolutely 100 mL', 'Men', 'A dark amber edition with a black base and a polished cap.', 4100.00, 5, 2),
    (8, 1, 1, 'UC-SWY-PW', 'Stronger With You Powerfully 100 mL', 'Men', 'A 100 mL bottle with a bold amber centre and smoked glass edges.', 4650.00, 0, 2),
    (9, 3, 2, 'UC-CH-CK', 'Calvin Klein Emblem Logo Cardholder', 'Men', 'A black card holder with a small emblem and a zip compartment.', 2650.00, 5, 2),
    (10, 3, 2, 'UC-CH-LV', 'Louis Vuitton Double Card Holder', 'Unisex', 'A compact double card holder with a dark monogram pattern.', 3200.00, 5, 2),
    (11, 4, 2, 'UC-WT-LV', 'Louis Vuitton Slender Wallet', 'Unisex', 'A slim folding wallet with a tonal monogram across the exterior.', 4200.00, 5, 2),
    (12, 4, 2, 'UC-WT-TH', 'Tommy Hilfiger Leather Card & Coin Wallet', 'Men', 'A black leather wallet that keeps cards and coins together.', 3500.00, 5, 2),
    (13, 1, 1, 'SG-SWY-AMBER', 'Emporio Armani Stronger With You Amber 100 mL (Unisex)', 'Unisex', 'An amber edition for all audiences in a gold-toned bottle.', 4950.00, 5, 2),
    (14, 1, 1, 'SG-LVEB', 'Lancôme La Vie Est Belle Eau de Parfum 100 mL', 'Women', 'A pale pink eau de parfum with a ribbon at the neck of the bottle.', 4700.00, 5, 2),
    (15, 3, 2, 'SG-W-CK', 'Calvin Klein Women''s Monogram Card Holder', 'Women', 'Gold monogram lettering and a matching logo on a black card holder.', 2750.00, 5, 2),
    (16, 3, 2, 'SG-W-TH', 'Tommy Hilfiger Women''s Signature Card Holder', 'Women', 'White contrast stitching frames the gold signature on black.', 2850.00, 5, 2),
    (17, 4, 2, 'SG-W-EA', 'Emporio Armani Women''s Black Leather Wallet', 'Women', 'A compact black leather wallet with a repeating eagle motif.', 4350.00, 5, 2),
    (18, 4, 2, 'SG-W-EAW1', 'Emporio Armani Women''s Long Wallet EAW1', 'Women', 'A long wallet with a patterned exterior and a fold-over flap.', 4450.00, 5, 2);

INSERT INTO customer_order (order_id, customer_id, promo_code_id, shipping_recipient, shipping_phone, shipping_address_line, shipping_city, shipping_postal_code, ordered_at, discount_amount) VALUES
    (101, 1, 1, 'Mona Adel', '01000000101', '12 Nile Street', 'Cairo', '11511', @today - INTERVAL 6 DAY + INTERVAL 10 HOUR, 1347.11),
    (102, 2, NULL, 'Karim Ali', '01000000102', '8 Tahrir Street', 'Giza', '12511', @today - INTERVAL 6 DAY + INTERVAL 14 HOUR, 0.00),
    (103, 1, 1, 'Mona Adel', '01000000101', '12 Nile Street', 'Cairo', '11511', @today - INTERVAL 3 DAY + INTERVAL 11 HOUR, 1408.67),
    (104, 3, 2, 'Salma Amin', '01000000103', '21 Sea Road', 'Alexandria', '21500', @today - INTERVAL 2 DAY + INTERVAL 16 HOUR, 1170.00);
INSERT INTO order_detail (order_id, product_id, quantity, unit_price_paid) VALUES
    (101, 1, 1, 7580.00), (101, 3, 2, 2945.56),
    (102, 2, 1, 2925), (102, 4, 1, 5250.00),
    (103, 3, 3, 2945.56), (103, 4, 1, 5250.00),
    (104, 2, 2, 2925);
INSERT INTO payment (order_id, payment_reference, method, amount_paid, paid_at) VALUES
    (101, 'SG-101', 'card', 12124.01, @today - INTERVAL 6 DAY + INTERVAL 10 HOUR),
    (102, 'SG-102', 'cash', 8175.00, @today - INTERVAL 6 DAY + INTERVAL 14 HOUR),
    (103, 'SG-103', 'card', 12678.01, @today - INTERVAL 3 DAY + INTERVAL 11 HOUR),
    (104, 'SG-104', 'card', 4680.00, @today - INTERVAL 2 DAY + INTERVAL 16 HOUR);

INSERT INTO supplier_order (supplier_order_id, supplier_id, admin_id, ordered_at) VALUES
    (301, 2, 1, @today - INTERVAL 5 DAY),
    (302, 1, 1, @today - INTERVAL 2 DAY),
    (303, 2, 1, @today - INTERVAL 1 DAY);
INSERT INTO supplier_order_item (supplier_order_id, product_id, quantity_ordered) VALUES
    (301, 3, 5), (301, 4, 3),
    (302, 1, 6), (302, 8, 10),
    (303, 5, 8);
UPDATE supplier_order SET received_at = @today - INTERVAL 4 DAY
WHERE supplier_order_id = 301 AND received_at IS NULL;

INSERT INTO active_cart (cart_id, customer_id) VALUES (201, 4), (202, 2), (203, 3);
INSERT INTO cart_item (cart_id, product_id, quantity) VALUES
    (201, 1, 1), (201, 3, 1), (203, 8, 1);
COMMIT;

SELECT DATE(p.paid_at) AS sales_date, COUNT(*) AS paid_orders,
       SUM(p.amount_paid + o.discount_amount) AS gross_sales_egp,
       SUM(o.discount_amount) AS discounts_egp, SUM(p.amount_paid) AS net_sales_egp
FROM payment AS p
JOIN customer_order AS o ON o.order_id = p.order_id
GROUP BY DATE(p.paid_at)
ORDER BY sales_date;

SELECT c.customer_id, c.full_name, COUNT(*) AS paid_orders, SUM(p.amount_paid) AS paid_egp
FROM customer AS c
JOIN customer_order AS o ON o.customer_id = c.customer_id
JOIN payment AS p ON p.order_id = o.order_id
GROUP BY c.customer_id, c.full_name
ORDER BY paid_egp DESC, c.customer_id;

SELECT pr.sku, pr.product_name, SUM(d.quantity) AS units_sold
FROM order_detail AS d
JOIN payment AS p ON p.order_id = d.order_id
JOIN product AS pr ON pr.product_id = d.product_id
GROUP BY pr.product_id, pr.sku, pr.product_name
ORDER BY units_sold DESC, pr.sku;

SELECT so.supplier_order_id, s.supplier_name, so.ordered_at,
       COUNT(i.product_id) AS product_lines, COALESCE(SUM(i.quantity_ordered), 0) AS units_due
FROM supplier_order AS so
JOIN supplier AS s ON s.supplier_id = so.supplier_id
LEFT JOIN supplier_order_item AS i ON i.supplier_order_id = so.supplier_order_id
WHERE so.received_at IS NULL
GROUP BY so.supplier_order_id, s.supplier_name, so.ordered_at
ORDER BY so.ordered_at, so.supplier_order_id;

SELECT pc.code, COUNT(p.order_id) AS redemptions,
       SUM(CASE WHEN p.order_id IS NOT NULL THEN o.discount_amount ELSE 0 END) AS discounts_egp
FROM promo_code AS pc
LEFT JOIN customer_order AS o ON o.promo_code_id = pc.promo_code_id
LEFT JOIN payment AS p ON p.order_id = o.order_id
GROUP BY pc.promo_code_id, pc.code
ORDER BY redemptions DESC, pc.code;
