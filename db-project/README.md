# Scent & Grain — E-Commerce Order Processing System

A Flask and MySQL store for perfumes and leather goods. Prices are in Egyptian pounds (EGP). Checkout records the payment method and amount locally. It does not process card charges or transfer funds.

## Requirements

- MySQL 8.0.16 or later (CHECK constraints are enforced from this version)
- Python 3.11 or later
- MySQL Workbench (recommended) or the MySQL command-line client

## 1. Create a fresh database

Run these scripts in order, in the same MySQL connection:

1. `database_DDL.sql` — creates `scent_and_grain`, all tables, constraints, triggers and stored procedures.
2. `database_DML.sql` — inserts the initial accounts, catalog, orders, supplier deliveries and cart data, then runs the five report queries.

The DDL starts with `DROP DATABASE IF EXISTS scent_and_grain`, so running it **deletes any existing `scent_and_grain` database** and rebuilds it empty. Back up anything you want to keep first. Run `database_DML.sql` after it to load the initial data. The setup assumes the MySQL 8 defaults for InnoDB and utf8mb4.

A fresh installation contains 13 tables, 12 paid orders and EGP 80,857.02 in payments. To verify:

```sql
USE scent_and_grain;
SHOW TABLES;
SELECT COUNT(*) AS paid_orders, SUM(amount_paid) AS net_sales_egp FROM payment;
```

Use Show to select all matches, in-stock products or sold-out products (zero stock). Sort by name, date added or price to see all matches. Best selling shows only products in paid orders, ranked by total units sold and then by number of paid orders. Shop all clears the view filter for that department.

Each of the four customers has one Processing, one Shipped and one Delivered order. Orders 101–104 retain their original statuses. Orders 111–118 are historical sales. Opening inventory already reflects those sales. New orders start in Processing.

Open Reports > Overview for net sales, average order value, paid units, product rankings, daily net sales, order status and inventory. Product totals use historical line prices before order discounts. Net sales use actual payments. Select a status or stock label to see its records.

## 2. Configure and run the website

Open this project folder in VS Code or a terminal. Create a virtual environment and install dependencies:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate
python -m pip install -r website/requirements.txt
```

Set the database connection environment variables before starting the site:

| Variable | Default | Purpose |
|---|---|---|
| `UC_DB_HOST` | `127.0.0.1` | MySQL host |
| `UC_DB_PORT` | `3306` | MySQL port |
| `UC_DB_USER` | `root` | MySQL username |
| `UC_DB_PASSWORD` | empty | MySQL password |
| `UC_DB_NAME` | `scent_and_grain` | Database name |
| `UC_WEB_PORT` | `8080` | Local web port |
| `UC_SECRET_KEY` | generated at startup | Set a stable random secret for deployment |

PowerShell setup:

```powershell
$env:UC_DB_USER = "root"
$env:UC_DB_PASSWORD = "your-local-mysql-password"
python website/app.py
```

Open `http://127.0.0.1:8080`. Stop the server with Ctrl+C. Do not commit real passwords or secret keys.

## 3. Initial accounts

These addresses are local store logins. The store does not send email. Use fresh credentials before exposing any installation to others.

The initial accounts on a fresh installation use the password `ScentGrain27!`.

| Role | Email | Starting state |
|---|---|---|
| Customer | `mahelragal2@gmail.com` | Perfume and card holder in cart |
| Customer | `mona@hotmail.com` | Mona Adel |
| Customer | `karim@yahoo.com` | Karim Ali |
| Customer | `salma@icloud.com` | Cart contains one Stronger With You Powerfully 100 mL; zero units are in stock |
| Admin | `mhelragal2@gmail.com` | Inventory, deliveries, promos and reports |

## 4. Store features

- **Admin:** create/edit products, search inventory, filter inventory by In stock (above the reorder level), Low stock (1 through the reorder level) or Out of stock (zero), place and receive supplier orders, review paid orders and shipping addresses under Orders, advance shipments from Processing to Shipped to Delivered, manage promo codes/categories/suppliers, and view the five reports.
- **Customer:** register/sign in, edit profile, change password, search/browse products, manage cart quantities, check out with a shipping address and card or cash, apply a promo, and view order history.
- **Promotions:** Each customer can use a code on two paid orders. Other customers have independent allowances. The quote checks prior payments and MySQL checks again during checkout.
- **Checkout:** the website checks current price and stock before showing the quote. The database checkout procedure rechecks stock under locks, records order lines and the payment, decrements inventory, clears the cart and commits as one transaction. A failed checkout rolls back.
- **Supplier receipt:** receiving a pending supplier order fires a trigger that adds received quantities to product stock. Repeated receipt is blocked by the procedure/trigger rules.

## 5. Database design and normalization note

The order stores `shipping_recipient`, `shipping_phone`, `shipping_address_line`, `shipping_city` and `shipping_postal_code` as an **order-time shipping snapshot**. There is no `address_id` foreign key and no duplicate `customer_address` insert. Each snapshot attribute describes the destination for that specific `order_id`; it does not depend on a separate address row. This preserves the destination used for historical orders even if the customer later moves, while avoiding the transitive dependency `order_id → address_id → address details`.

`order_detail` has the composite key `(order_id, product_id)`; its quantity and paid unit price depend on the whole key. Product category and supplier descriptions remain in their own lookup tables. `unit_price_paid` is historical transaction data, not a copy of the current catalog price.

Phone numbers accept an optional leading `+`, digits, spaces, parentheses and hyphens, with length constrained by the database and form validation. Product prices must be greater than zero; free products are not part of this store's business rules.

## 6. Project files

- `database_DDL.sql` — schema, constraints, triggers and procedures.
- `database_DML.sql` — initial records and report queries.
- `website/app.py` — Flask routes, validation, sessions and database operations.
- `website/templates/` — customer and admin HTML templates.
- `website/static/style.css` — site styling.
- `website/reports.py` — report query definitions.
- `website/requirements.txt` — Python dependencies.
- `report.pdf` — features, ERD, schema, normalization, screens and the supplied team roster.

## Branded catalog

The catalog has 18 products. MySQL stores each product's SKU, audience, price, stock and supplier. Flask uses the SKU to look up its photo filename in `website/catalog_photos.json`. The browser loads the image file from `website/static/products/`. Keeping the photos as static files lets the browser cache them and keeps image downloads separate from checkout queries. Products without a matching photo use a category illustration. When a SKU changes, its photo mapping needs to be updated too.

All fragrances share one Perfumes category. Select Men, Women or Unisex when creating or editing a product. The shop uses the stored audience to group products. Shop and inventory searches treat %, _ and ! as literal characters.

Orchid Quay Fragrances and Cedar Loom Leather are fictional suppliers. Their contact fields are empty and their orders are classroom examples.

The brand names identify the products featured in the course project. The repository includes third-party photographs and makes no claim to ownership of them.

To check how the store handles insufficient stock, sign in as Salma, open her cart and review the order. The store reports that Stronger With You Powerfully is unavailable. Order 302 includes ten bottles of this perfume, so confirming that delivery makes it available again.
