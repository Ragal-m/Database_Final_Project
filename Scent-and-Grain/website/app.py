import os
import sys
from getpass import getpass
import json
from pathlib import Path
import re
import secrets
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime

import bcrypt
import pymysql
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from reports import REPORTS

app = Flask(__name__)
with Path(__file__).with_name("catalog_photos.json").open(encoding="utf-8") as catalog_file:
    app.jinja_env.globals["catalog_photos"] = json.load(catalog_file)
app.config.update(SECRET_KEY=os.environ.get("UC_SECRET_KEY") or secrets.token_hex(32),
                  SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
STAGES = ("Processing", "Shipped", "Delivered")
ADMIN = {"fulfillment", "inventory", "product", "deliveries", "promos", "reports", "categories", "suppliers"}
CUSTOMER = {"account", "orders", "cart", "checkout"}

AUDIENCES = ("Men", "Women", "Unisex")

def db():
    if "connection" not in g:
        g.connection = pymysql.connect(host=os.getenv("UC_DB_HOST","127.0.0.1"),
            port=int(os.getenv("UC_DB_PORT","3306")), user=os.getenv("UC_DB_USER","root"),
            password=os.getenv("UC_DB_PASSWORD",""), database=os.getenv("UC_DB_NAME","scent_and_grain"),
            charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor, autocommit=True, connect_timeout=4)
    return g.connection

@app.teardown_appcontext
def close_connection(_error):
    if "connection" in g:
        g.connection.close()

def fetch(sql, args=()):
    with db().cursor() as cur:
        cur.execute(sql, args or None)
        return cur.fetchall()

def first(sql,args=()):
    return next(iter(fetch(sql,args)),{})

def write(sql,args=()):
    with db().cursor() as cur:
        cur.execute(sql,args)
        return cur.lastrowid

def required(role):
    if session.get("role") != role:
        abort(403)

def stock_group(product):
    if product["stock_quantity"] == 0:
        return "out"
    if product["stock_quantity"] <= product["reorder_level"]:
        return "low"
    return "in"

def visit(page, message=None, **params):
    if message:
        flash(message)
    return redirect(url_for("index",p=page,**params),303)

def number(value, minimum=1):
    value=str(value)
    if not value.isdecimal() or not minimum <= int(value) <= 4294967295:
        raise ValueError("Enter a valid whole number.")
    return int(value)

def who(role,uid):
    session.clear()
    session.update(role=role,uid=uid,csrf=secrets.token_hex(32))

def cart():
    return fetch("""SELECT p.product_id,p.product_name,p.current_price,p.stock_quantity,p.is_active,
        i.quantity,p.current_price*i.quantity AS line_total FROM active_cart c
        JOIN cart_item i USING(cart_id) JOIN product p USING(product_id)
        WHERE c.customer_id=%s ORDER BY p.product_id""",(session["uid"],))

def handle_action():
    f=request.form
    if not secrets.compare_digest(session["csrf"],f.get("csrf","")):
        abort(400)
    action=f.get("action")
    uid=session.get("uid")
    if action=="logout":
        session.clear()
        return visit("shop")
    if action=="login":
        role="admin" if f.get("role")=="admin" else "customer"
        u=first(f"SELECT * FROM {role} WHERE email=%s",(f.get("email","").strip(),))
        pw=f.get("password","").encode()
        if not u or len(pw)>72 or not bcrypt.checkpw(pw,u["password_hash"].encode()):
            raise ValueError("Email or password is incorrect.")
        who(role,u[role+"_id"])
        session["display_name"]=u["full_name"]
        target=request.args.get("next")
        if target in (ADMIN if role=="admin" else CUSTOMER):
            return visit(target)
        return visit("inventory" if role=="admin" else "shop")
    if action in {"profile","signup"}:
        name=f.get("full_name","").strip()
        email=f.get("email","").strip()
        if not name or len(name)>120 or len(email)>254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email):
            raise ValueError("Enter a name and valid email.")
        if action=="signup":
            pw=f.get("password","").encode()
            if not 8<=len(pw)<=72:
                raise ValueError("Use a password of 8 to 72 bytes.")
            new_id=write("INSERT INTO customer(full_name,email,password_hash) VALUES(%s,%s,%s)",
                         (name,email,bcrypt.hashpw(pw,bcrypt.gensalt()).decode()))
            who("customer",new_id)
            return visit("shop")
        required("customer")
        write("UPDATE customer SET full_name=%s,email=%s WHERE customer_id=%s",(name,email,uid))
        return visit("account","Account updated.")
    if action=="password":
        required("customer")
        old=f.get("old_password","").encode()
        new=f.get("new_password","").encode()
        confirm=f.get("confirm_password","").encode()
        current=first("SELECT password_hash FROM customer WHERE customer_id=%s",(uid,))
        if not current or len(old)>72 or not bcrypt.checkpw(old,current["password_hash"].encode()):
            raise ValueError("Current password is incorrect.")
        if not 8<=len(new)<=72 or new!=confirm:
            raise ValueError("New password must be 8 to 72 bytes and both entries must match.")
        write("UPDATE customer SET password_hash=%s WHERE customer_id=%s",(bcrypt.hashpw(new,bcrypt.gensalt()).decode(),uid))
        return visit("account","Password changed.")
    if action in {"add","set","remove","quote","pay"}:
        required("customer")
    elif action in {"advance","product","promo","supply","receive","category","supplier"}:
        required("admin")
    else:
        abort(400)
    if action in {"add","set","remove"}:
        pid=number(f.get("product_id"))
        db().begin()
        write("INSERT INTO active_cart(customer_id) VALUES(%s) ON DUPLICATE KEY UPDATE cart_id=cart_id",(uid,))
        cid=first("SELECT cart_id FROM active_cart WHERE customer_id=%s FOR UPDATE",(uid,))["cart_id"]
        if action=="remove":
            write("DELETE FROM cart_item WHERE cart_id=%s AND product_id=%s",(cid,pid))
        else:
            qty=number(f.get("quantity"))
            p=first("SELECT * FROM product WHERE product_id=%s FOR SHARE",(pid,))
            old=first("SELECT quantity FROM cart_item WHERE cart_id=%s AND product_id=%s FOR UPDATE",(cid,pid))
            if action=="add":
                qty+=old.get("quantity",0)
            if not p or not p["is_active"] or qty>p["stock_quantity"]:
                raise ValueError("Requested quantity exceeds available stock.")
            write("INSERT INTO cart_item VALUES(%s,%s,%s) ON DUPLICATE KEY UPDATE quantity=%s",(cid,pid,qty,qty))
        db().commit()
        session.pop("quote",None)
        return visit("cart","Cart updated.")
    if action=="quote":
        lines=cart()
        if not lines:
            raise ValueError("Your cart is empty.")
        for line in lines:
            current=first("SELECT stock_quantity,is_active,current_price FROM product WHERE product_id=%s",(line["product_id"],))
            if not current or not current["is_active"] or current["stock_quantity"] < line["quantity"]:
                raise ValueError(f"{line['product_name']} is unavailable or no longer has enough stock. Update your cart.")
            if current["current_price"] != line["current_price"]:
                raise ValueError(f"The price of {line['product_name']} changed. Review your cart again.")
        recipient=f.get("recipient","").strip()
        phone=f.get("phone","").strip()
        address_line=f.get("address_line","").strip()
        city=f.get("city","").strip()
        postal=f.get("postal_code","").strip()
        method=f.get("method","").strip()
        if not recipient or len(recipient)>120 or not re.fullmatch(r"\+?[0-9][0-9 ()-]{5,24}",phone) or not address_line or len(address_line)>255 or not city or len(city)>100 or len(postal)>20:
            raise ValueError("Complete the shipping details using the displayed field limits.")
        if method not in {"card","cash"}:
            raise ValueError("Choose card or cash as the payment method.")
        sub=sum(i["line_total"] for i in lines)
        code=f.get("code","").strip()
        rate=Decimal(0)
        if code:
            promo=first("SELECT promo_code_id,discount_percent FROM promo_code WHERE code=%s AND is_active=1 AND starts_at<=NOW() AND (ends_at IS NULL OR ends_at>NOW())",(code,))
            if not promo:
                raise ValueError("This promo code is unavailable.")
            used=first("""SELECT COUNT(*) AS uses_so_far FROM customer_order o
                JOIN payment p USING(order_id) WHERE customer_id=%s AND promo_code_id=%s""",
                (uid,promo["promo_code_id"]))
            if used["uses_so_far"]>=2:
                raise ValueError("You have already used this promo code twice.")
            rate=promo["discount_percent"]
        discount=(sub*rate/100).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
        session["quote"]=dict(sub=str(sub),discount=str(discount),total=str(sub-discount),code=code,
            method=method,recipient=recipient,phone=phone,address_line=address_line,city=city,
            postal_code=postal,ref=secrets.token_hex(16))
        return visit("checkout")
    if action=="pay":
        quote=session.get("quote",{})
        if not quote or not secrets.compare_digest(quote["ref"],f.get("reference","")):
            raise ValueError("Review your cart before paying.")
        write("CALL checkout(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,@uc_order)",(
            uid,quote["code"] or None,"SG-"+quote["ref"],quote["total"],quote["method"],
            quote["recipient"],quote["phone"],quote["address_line"],quote["city"],quote["postal_code"] or None))
        oid=first("SELECT @uc_order AS id")["id"]
        session.pop("quote")
        return visit("orders",f"Order #{oid} is complete.")
    if action=="advance":
        oid=number(f.get("order_id"))
        stage=f.get("stage")
        if stage not in STAGES[:-1]:
            raise ValueError("Choose a valid shipping step.")
        next_stage=STAGES[STAGES.index(stage)+1]
        with db().cursor() as cur:
            cur.execute("""UPDATE customer_order o JOIN payment p USING(order_id)
                SET o.fulfillment_status=%s WHERE o.order_id=%s AND o.fulfillment_status=%s""",
                (next_stage,oid,stage))
            if cur.rowcount!=1:
                raise ValueError("Order status changed. Check the latest status before continuing.")
        return visit("fulfillment",f"Order #{oid} is now {next_stage.lower()}.")
    if action=="product":
        pid=number(f.get("id"),0)
        product_name=f.get("name","").strip()
        sku=f.get("sku","").strip()
        if not product_name or len(product_name)>160 or not sku or len(sku)>60 or not re.fullmatch(r"\d{1,10}(\.\d{1,2})?",f.get("price","")) or Decimal(f.get("price","0")) <= 0:
            raise ValueError("Enter a product name (max 160), SKU (max 60) and valid price.")
        audience=f.get("audience")
        if audience not in AUDIENCES:
            raise ValueError("Choose Men, Women or Unisex.")
        values=(product_name,sku,audience,number(f.get("category")),number(f.get("supplier")),
                f["price"],number(f.get("level"),0),int("active" in f))
        if pid:
            write("""UPDATE product SET product_name=%s,sku=%s,audience=%s,category_id=%s,supplier_id=%s,
                current_price=%s,reorder_level=%s,is_active=%s WHERE product_id=%s""",values+(pid,))
        else:
            write("""INSERT INTO product(product_name,sku,audience,category_id,supplier_id,current_price,
                reorder_level,is_active,stock_quantity) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",values+(number(f.get("stock"),0),))
        saved=first("SELECT stock_quantity,reorder_level FROM product WHERE sku=%s",(sku,))
        return visit("inventory","Product saved.",stock=stock_group(saved))
    if action=="promo":
        pid=number(f.get("id"),0)
        code=f.get("code","").strip()
        if not code or len(code)>40 or not re.fullmatch(r"\d{1,3}(\.\d{1,2})?",f.get("percent","")) or not 0<Decimal(f["percent"])<=100:
            raise ValueError("Enter a code and valid percentage.")
        try:
            start=datetime.fromisoformat(f.get("starts",""))
            end=datetime.fromisoformat(f["ends"]) if f.get("ends") else None
            if start.tzinfo or start.year<1000 or (end and (end.tzinfo or end.year<1000)):
                raise ValueError
        except ValueError:
            raise ValueError("Enter valid start and end dates.")
        if end and end<=start:
            raise ValueError("The end date must be after the start date.")
        values=(code,f["percent"],start,end,int("active" in f))
        if pid:
            write("UPDATE promo_code SET code=%s,discount_percent=%s,starts_at=%s,ends_at=%s,is_active=%s WHERE promo_code_id=%s",values+(pid,))
        else:
            write("INSERT INTO promo_code(code,discount_percent,starts_at,ends_at,is_active) VALUES(%s,%s,%s,%s,%s)",values)
        return visit("promos","Promo code saved.")
    if action in {"category","supplier"}:
        pid=number(f.get("id"),0)
        if action=="category":
            name=f.get("name","").strip()
            if not name or len(name)>80:
                raise ValueError("Category name is required (maximum 80 characters).")
            if pid:
                write("UPDATE category SET category_name=%s WHERE category_id=%s",(name,pid))
            else:
                write("INSERT INTO category(category_name) VALUES(%s)",(name,))
            return visit("categories","Category saved.")
        name=f.get("name","").strip()
        email=f.get("email","").strip() or None
        phone=f.get("phone","").strip() or None
        if not name or len(name)>150 or (email and (len(email)>254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email))) or (phone and (len(phone)>30 or not re.fullmatch(r"\+?[0-9][0-9 ()-]{5,24}",phone))):
            raise ValueError("Enter a supplier name and valid optional contact details.")
        if pid:
            write("UPDATE supplier SET supplier_name=%s,contact_email=%s,contact_phone=%s WHERE supplier_id=%s",(name,email,phone,pid))
        else:
            write("INSERT INTO supplier(supplier_name,contact_email,contact_phone) VALUES(%s,%s,%s)",(name,email,phone))
        return visit("suppliers","Supplier saved.")
    if action=="supply":
        db().begin()
        oid=write("INSERT INTO supplier_order(supplier_id,admin_id) VALUES(%s,%s)",(number(f.get("supplier")),uid))
        lines=[(number(k[6:-1]),number(v)) for k,v in f.items() if re.fullmatch(r"units\[\d+\]",k) and v not in {"","0"}]
        if not lines:
            raise ValueError("Enter at least one delivery quantity.")
        for pid,qty in lines:
            write("INSERT INTO supplier_order_item VALUES(%s,%s,%s)",(oid,pid,qty))
        db().commit()
        return visit("deliveries",f"Supplier order #{oid} placed.")
    write("CALL receive_delivery(%s)",(number(f.get("id")),))
    return visit("deliveries","Delivery received. Stock is up to date.")

def shop_options(data, args):
    categories = data["categories"]
    perfumes = {c["category_id"] for c in categories if "perfume" in c["category_name"].lower()}
    departments = {0: "Perfumes"} if perfumes else {}
    for c in categories:
        if c["category_name"].lower() in ("card holders", "wallets"):
            departments[c["category_id"]] = c["category_name"]
    menus = {key: {group: [] for group in AUDIENCES} for key in departments}
    for item in fetch("""
        SELECT p.sku, p.product_name, p.audience, p.category_id
        FROM product p
        WHERE p.is_active = 1 ORDER BY p.product_name
    """):
        key = 0 if item["category_id"] in perfumes else item["category_id"]
        if key not in menus:
            continue
        menus[key][item["audience"]].append(item)

    cat = data["cat"]
    audience = args.get("audience" if cat else "perfumes", "")
    if cat not in menus or audience not in (*AUDIENCES, "all"):
        audience = ""
    items = list(data["items"])
    if audience:
        groups = menus[cat]
        choices = groups.values() if audience == "all" else [groups[audience]]
        skus = {p["sku"] for group in choices for p in group}
        items = [p for p in items if p["sku"] in skus]

    sorts = {"all":"Name: A to Z", "newest":"Newest first", "high":"Price: High to Low",
             "low":"Price: Low to High", "best":"Best selling"}
    sort=args.get("sort","all")
    if sort not in sorts:
        sort="all"
    view=args.get("view","all")
    if view=="sold":
        view="out"
    if view=="out":
        items=[p for p in items if p["stock_quantity"]==0]
    elif view=="in":
        items=[p for p in items if p["stock_quantity"]>0]
    else:
        view="all"
    if sort=="best":
        sales=fetch("""SELECT d.product_id, SUM(d.quantity) AS units, COUNT(DISTINCT d.order_id) AS orders_count
            FROM order_detail d JOIN payment pay USING(order_id)
            GROUP BY d.product_id
            ORDER BY units DESC, orders_count DESC, d.product_id""")
        matches={p["product_id"]:p for p in items}
        items=[dict(matches[row["product_id"]], units_sold=row["units"])
               for row in sales if row["product_id"] in matches]
    elif sort in ("low","high"):
        items.sort(key=lambda p:p["current_price"],reverse=sort=="high")
    elif sort=="all":
        items.sort(key=lambda p:p["product_name"].casefold())
    data["view"]=view

    title = next((c["category_name"] for c in categories if c["category_id"] == data["cat"]), "The collection")
    if audience:
        prefix = {"all": "All", "Men": "Men’s", "Women": "Women’s", "Unisex": "Unisex"}
        title = prefix[audience] + " " + departments[cat].lower()
    data.update(items=items, departments=departments, menus=menus, perfume_ids=perfumes, audience=audience,
                sort=sort, sorts=sorts, collection_title=title)


def dashboard():
    daily=fetch(REPORTS["sales"][1])
    revenue=sum(day["net_sales_egp"] for day in daily)
    paid=sum(day["paid_orders"] for day in daily)
    products=fetch("""SELECT pr.product_name, pr.product_id, SUM(d.quantity) AS units,
        SUM(d.quantity*d.unit_price_paid) AS gross, COUNT(DISTINCT d.order_id) AS orders_count
        FROM order_detail d JOIN payment pay USING(order_id) JOIN product pr USING(product_id)
        GROUP BY pr.product_id, pr.product_name
        ORDER BY units DESC, orders_count DESC, pr.product_id""")
    stages={stage:0 for stage in STAGES}
    for row in fetch("""SELECT fulfillment_status, COUNT(*) AS n FROM customer_order
                        JOIN payment USING(order_id) GROUP BY fulfillment_status"""):
        stages[row["fulfillment_status"]]=row["n"]
    stock={"in":0,"low":0,"out":0}
    for row in fetch("SELECT stock_quantity,reorder_level FROM product"):
        stock[stock_group(row)]+=1
    return dict(revenue=revenue, paid=paid, units=sum(p["units"] for p in products),
                average=revenue/paid if paid else 0, daily=daily[-7:], best=products[:5],
                gross=sorted(products,key=lambda p:-p["gross"])[:5], stages=stages, stock=stock)

def context(page):
    a=request.args
    data={}
    if page=="product":
        data["audiences"]=AUDIENCES
    if page in {"shop","product"}:
        data["categories"]=fetch("SELECT * FROM category ORDER BY category_id")
    if page in {"deliveries","product"}:
        data["suppliers"]=fetch("SELECT * FROM supplier ORDER BY supplier_id")
    if page in {"shop","inventory"}:
        q=a.get("q","").strip()
        cat=a.get("category",0,type=int)
        literal = q.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        pattern = literal if page == "shop" and q.casefold() == "all" else "%" + literal + "%"
        items = fetch("""
            SELECT p.*, c.category_name, s.supplier_name
            FROM product p JOIN category c USING(category_id) JOIN supplier s USING(supplier_id)
            WHERE (%s=0 OR p.is_active=1) AND (%s=0 OR p.category_id=%s)
              AND (p.product_name LIKE %s ESCAPE '!' OR (%s AND p.sku LIKE %s ESCAPE '!'))
            ORDER BY CASE WHEN %s THEN p.product_id END DESC, p.product_id
        """, (page=="shop", cat, cat, pattern, page=="inventory", pattern, page=="shop"))
        data.update(q=q, cat=cat, items=items)
        if page == "shop":
            shop_options(data, a)
        if page == "inventory":
            stock = a.get("stock", "low" if "low" in a else "in")
            if stock == "none":
                stock = "out"
            if stock not in ("in", "low", "out"):
                stock = "in"
            data.update(stock=stock, items=[p for p in items if stock_group(p)==stock])
            pending = fetch("""
                SELECT i.product_id, i.supplier_order_id, i.quantity_ordered
                FROM supplier_order_item i JOIN supplier_order o USING(supplier_order_id)
                WHERE o.received_at IS NULL ORDER BY i.supplier_order_id DESC
            """)
            data["pending"] = {}
            for line in pending:
                data["pending"].setdefault(line["product_id"], []).append(line)
    if page=="account":
        data["u"]=first("SELECT full_name,email FROM customer WHERE customer_id=%s",(session["uid"],))
    if page in {"cart","checkout"}:
        data["items"]=cart()
        data["subtotal"]=sum(p["line_total"] for p in data["items"])
    if page in {"orders","fulfillment"}:
        status=a.get("status","")
        if status not in STAGES:
            status=""
        if page=="orders":
            condition,args="o.customer_id=%s",(session["uid"],)
        else:
            condition,args="(%s='' OR o.fulfillment_status=%s)",(status,status)
            data.update(stages=STAGES,status=status)
        orders=fetch(f"""SELECT o.*,pc.code,p.amount_paid,p.method FROM customer_order o JOIN payment p USING(order_id)
            LEFT JOIN promo_code pc ON pc.promo_code_id=o.promo_code_id WHERE {condition}
            ORDER BY ordered_at DESC,o.order_id DESC""",args)
        for o in orders:
            o["lines"]=fetch("""SELECT product_name,quantity,unit_price_paid unit_price_egp,quantity*unit_price_paid line_total_egp
                FROM order_detail JOIN product USING(product_id) WHERE order_id=%s""",(o["order_id"],))
        data["orders"]=orders
    if page in {"product","promos","categories","suppliers"}:
        pid=a.get("id",0,type=int)
        table,key={"product":("product","product_id"),"promos":("promo_code","promo_code_id"),
                   "categories":("category","category_id"),"suppliers":("supplier","supplier_id")}[page]
        data["item"]=first(f"SELECT * FROM {table} WHERE {key}=%s",(pid,)) if pid else {}
        if pid and not data["item"]:
            abort(404)
    if page=="categories":
        data["records"]=fetch("SELECT * FROM category ORDER BY category_name")
    if page=="suppliers":
        data["records"]=fetch("SELECT * FROM supplier ORDER BY supplier_name")
    if page=="promos":
        data["now"]=datetime.now().strftime("%Y-%m-%dT%H:%M")
        data["promos"]=fetch("""SELECT *,CASE WHEN NOT is_active THEN 'Disabled' WHEN starts_at>NOW() THEN 'Scheduled'
            WHEN ends_at<=NOW() THEN 'Expired' ELSE 'Active' END status FROM promo_code ORDER BY code""")
    if page=="deliveries":
        sid=a.get("supplier",data["suppliers"][0]["supplier_id"] if data["suppliers"] else 0,type=int)
        selected = a.get("product", 0, type=int)
        data.update(sid=sid, selected=selected, items=fetch(
            "SELECT * FROM product WHERE supplier_id=%s ORDER BY (product_id=%s) DESC, product_name",
            (sid, selected)))
        data["orders"]=fetch("""SELECT o.*,s.supplier_name FROM supplier_order o JOIN supplier s USING(supplier_id)
            ORDER BY received_at IS NULL DESC,ordered_at DESC,supplier_order_id DESC""")
        for o in data["orders"]:
            o["lines"]=fetch("""SELECT product_name,quantity_ordered FROM supplier_order_item JOIN product USING(product_id)
                WHERE supplier_order_id=%s""",(o["supplier_order_id"],))
    if page=="reports":
        key=a.get("report","overview")
        if key in REPORTS:
            label,sql=REPORTS[key]
            data.update(reports=REPORTS,key=key,label=label,records=fetch(sql))
        else:
            data.update(reports=REPORTS,key="overview",**dashboard())
    return data

@app.template_filter("money")
def money(value):
    return f"EGP {Decimal(value):,.2f}"

def error_message(exc):
    if isinstance(exc,ValueError):
        return str(exc)
    code=exc.args[0]
    if code==1644 and "Paid amount differs" in str(exc):
        return "A price changed. Please review your cart again."
    if code==1644:
        return exc.args[1]
    if code == 1062 and session.get("role") != "admin":
        return "That email address is already in use."
    return {1062:"That email, SKU or code is already in use.",1213:"Concurrent change. Please retry.",
            1205:"Concurrent change. Please retry.",2003:"Check the MySQL connection settings in README.md.",
            1045:"MySQL rejected the server login. Restart Flask and enter your MySQL Workbench password in the terminal.",1049:"Install or select the project database."}.get(code,
            "Check the values, dates and references, then try again.")

@app.route("/",methods=["GET","POST"])
def index():
    session.setdefault("csrf",secrets.token_hex(32))
    page=request.args.get("p","shop")
    if page == "shop" and request.method == "GET" and "search" in request.args and not request.args.get("q", "").strip():
        return redirect(url_for("index", p="shop"))
    if page in ADMIN | CUSTOMER and not session.get("role") and request.method=="GET":
        return redirect(url_for("index",p="login",next=page))
    if page in ADMIN:
        required("admin")
    elif page in CUSTOMER:
        required("customer")
    elif page not in {"shop","signup","login"}:
        abort(404)
    error=None
    if request.method=="POST":
        try:
            return handle_action()
        except (ValueError,pymysql.MySQLError) as exc:
            if "connection" in g:
                g.connection.rollback()
            if request.form.get("action")=="pay":
                session.pop("quote",None)
            error=error_message(exc)
    try:
        data=context(page)
    except pymysql.MySQLError as exc:
        return render_template("base.html",page=page,error=error_message(exc)),503
    template="admin.html" if page in ADMIN else "store.html"
    return render_template(template,page=page,error=error,**data)

def check_database():
    while True:
        try:
            with app.app_context():
                first("SELECT 1 FROM admin LIMIT 1")
            return
        except pymysql.MySQLError as exc:
            if exc.args[0] != 1045 or not sys.stdin.isatty():
                raise SystemExit(error_message(exc)) from None
            user = os.getenv("UC_DB_USER", "root")
            host = os.getenv("UC_DB_HOST", "127.0.0.1")
            print(f"MySQL rejected the connection for {user} at {host}.")
            password = getpass("Enter the MySQL Workbench password (Ctrl+C to cancel): ")
            os.environ["UC_DB_PASSWORD"] = password

if __name__=="__main__":
    check_database()
    app.run(host="127.0.0.1",port=int(os.getenv("UC_WEB_PORT","8080")))

