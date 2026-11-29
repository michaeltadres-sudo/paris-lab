"""Demo data, users and roles for the ERPNext Playground (stock ERPNext 16.60.0).

Everything here is invented demo data: names end in "(Demo)" or start with "Lab"/"DEMO". No PARIS data, no real people.
Uses only ERPNext's own REST API as Administrator on the local Codespace instance. Safe to rerun: existing records are kept.
Prints one "STEP <name>=OK|FAIL" line per step, "USER ..." lines for the login sheet, and a final "SEED RESULT" line.
"""
import datetime as dt
import json
import os
import random
import traceback

import requests

URL = "http://localhost:8080"
S = requests.Session()
S.post(URL + "/api/method/login", data={"usr": "Administrator", "pwd": "admin"}, timeout=60).raise_for_status()  # pwd.yml default, replaced right after this script
R1, A1 = "Lab Demo Retail", "LDR"     # created by the setup wizard
R2, A2 = "Lab Demo Factory", "LDF"
USER_PW = os.environ["LAB_USER_PW"]  # generated at setup time by up.sh; never stored in the repository
TODAY = dt.date.today()
random.seed(2026)
results = []


def err(what, r):
    try:
        j = r.json()
        return RuntimeError(f"{what} {r.status_code}: {j.get('exception') or ''} {str(j.get('_server_messages') or '')[:400]}")
    except Exception:
        return RuntimeError(f"{what} {r.status_code}: {r.text[:400]}")


def call(method, **data):
    r = S.post(f"{URL}/api/method/{method}", data=data, timeout=900)
    if r.status_code >= 400:
        raise err(method, r)
    return r.json().get("message")


def insert(doc):
    r = S.post(f"{URL}/api/resource/{doc['doctype']}", json=doc, timeout=900)
    if r.status_code >= 400:
        raise err("insert " + doc["doctype"], r)
    return r.json()["data"]


def get_list(doctype, fields=("name",), filters=None, limit=0):
    args = {"doctype": doctype, "fields": json.dumps(list(fields)), "limit_page_length": limit}
    if filters:
        args["filters"] = json.dumps(filters)
    return call("frappe.client.get_list", **args)


def exists(doctype, filters):
    return bool(get_list(doctype, ["name"], filters, 1))


def ensure(doctype, filters, doc):
    found = get_list(doctype, ["name"], filters, 1)
    return found[0]["name"] if found else insert({"doctype": doctype, **doc})["name"]


def step(name):
    def wrap(fn):
        try:
            fn()
            results.append((name, True))
            print(f"STEP {name}=OK", flush=True)
        except Exception as e:
            results.append((name, False))
            print(f"STEP {name}=FAIL {e}", flush=True)
            traceback.print_exc()
        return fn
    return wrap


def first(doctype, filters=None):
    return get_list(doctype, ["name"], filters, 1)[0]["name"]


def acc(company, account_type=None, root=None, name_like=None, group=0):
    f = {"company": company, "is_group": group}
    if account_type:
        f["account_type"] = account_type
    if root:
        f["root_type"] = root
    if name_like:
        f["name"] = ["like", name_like]
    return first("Account", f)


# ---------- master data ----------
@step("second_company_and_fiscal_years")
def _():
    if not exists("Company", {"name": R2}):
        insert({"doctype": "Company", "company_name": R2, "abbr": A2, "default_currency": "EGP", "country": "Egypt",
                "create_chart_of_accounts_based_on": "Standard Template", "chart_of_accounts": "Standard"})
    for y in (2026, 2027):
        name = str(y)
        if not exists("Fiscal Year", {"name": name}):
            insert({"doctype": "Fiscal Year", "year": name, "year_start_date": f"{y}-01-01", "year_end_date": f"{y}-12-31",
                    "companies": [{"company": R1}, {"company": R2}]})


@step("branches_and_warehouses")
def _():
    for b in ("Downtown Branch", "Mall Branch"):
        ensure("Branch", {"name": b}, {"branch": b})
    parent = first("Warehouse", {"company": R1, "is_group": 1})
    for w in ("Downtown Store", "Mall Store"):
        ensure("Warehouse", {"warehouse_name": w, "company": R1}, {"warehouse_name": w, "company": R1, "parent_warehouse": parent})


ITEMS = [  # code, name, cost, price
    ("DEMO-TSH", "Cotton T-shirt (Demo)", 120, 249), ("DEMO-POLO", "Polo Shirt (Demo)", 180, 349),
    ("DEMO-JNS", "Denim Jeans (Demo)", 260, 549), ("DEMO-CHN", "Chino Trousers (Demo)", 230, 469),
    ("DEMO-HOOD", "Hoodie (Demo)", 300, 599), ("DEMO-JKT", "Light Jacket (Demo)", 450, 899),
    ("DEMO-DRS", "Summer Dress (Demo)", 280, 579), ("DEMO-SKT", "Pleated Skirt (Demo)", 190, 389),
    ("DEMO-BLZ", "Blouse (Demo)", 170, 339), ("DEMO-SCF", "Scarf (Demo)", 60, 129),
    ("DEMO-BELT", "Leather Belt (Demo)", 90, 199), ("DEMO-SOCK", "Socks 3-pack (Demo)", 40, 89),
]
RAW = [("DEMO-FAB", "Cotton Fabric (Demo)", "Meter", 55), ("DEMO-THR", "Thread Spool (Demo)", "Nos", 8),
       ("DEMO-BTN", "Buttons pack (Demo)", "Nos", 4)]


@step("items_and_prices")
def _():
    for uom in ("Meter",):
        ensure("UOM", {"name": uom}, {"uom_name": uom})
    for i, (code, name, cost, price) in enumerate(ITEMS):
        ensure("Item", {"name": code}, {"item_code": code, "item_name": name, "item_group": "Products", "stock_uom": "Nos",
                                         "is_stock_item": 1, "valuation_rate": cost, "standard_rate": price,
                                         "barcodes": [{"barcode": f"62200000{i:04d}"}]})
        ensure("Item Price", {"item_code": code, "price_list": "Standard Buying"},
               {"item_code": code, "price_list": "Standard Buying", "price_list_rate": cost})
    for code, name, uom, cost in RAW:
        ensure("Item", {"name": code}, {"item_code": code, "item_name": name, "item_group": "Raw Material", "stock_uom": uom,
                                         "is_stock_item": 1, "valuation_rate": cost})
        ensure("Item Price", {"item_code": code, "price_list": "Standard Buying"},
               {"item_code": code, "price_list": "Standard Buying", "price_list_rate": cost})
    ensure("Item", {"name": "DEMO-SHIRT-MFG"}, {"item_code": "DEMO-SHIRT-MFG", "item_name": "Factory Shirt (Demo)",
                                               "item_group": "Products", "stock_uom": "Nos", "is_stock_item": 1,
                                               "valuation_rate": 150, "standard_rate": 320})


CUSTOMERS = ["Ahmed Demo", "Mona Demo", "Karim Demo", "Sara Demo", "Youssef Demo", "Nour Demo",
             "Demo Wholesale Co.", "Demo Uniforms LLC"]
SUPPLIERS = ["Demo Textiles", "Demo Garments Supply", "Demo Accessories", "Demo Packaging", "Demo Logistics"]


@step("customers_and_suppliers")
def _():
    cg = first("Customer Group", {"is_group": 0})
    terr = first("Territory", {"is_group": 0})
    for c in CUSTOMERS:
        ensure("Customer", {"customer_name": c}, {"customer_name": c, "customer_group": cg, "territory": terr,
                                                  "customer_type": "Company" if "Co" in c or "LLC" in c else "Individual"})
    sg = first("Supplier Group", {"is_group": 0})
    for s in SUPPLIERS:
        ensure("Supplier", {"supplier_name": s}, {"supplier_name": s, "supplier_group": sg})


@step("opening_stock")
def _():
    if exists("Stock Reconciliation", {"purpose": "Opening Stock", "docstatus": 1}):
        return
    for company, abbr, whs, codes in (
        (R1, A1, [f"Downtown Store - {A1}", f"Mall Store - {A1}"], [c for c, *_ in ITEMS]),
        (R2, A2, [f"Stores - {A2}"], [c for c, *_ in RAW]),
    ):
        cost = {c: x for c, _, x, _ in ITEMS} | {c: x for c, _, _, x in RAW}
        rows = [{"item_code": c, "warehouse": w, "qty": random.randint(15, 60) * (10 if company == R2 else 1),
                 "valuation_rate": cost[c]} for w in whs for c in codes]
        insert({"doctype": "Stock Reconciliation", "company": company, "purpose": "Opening Stock",
                "posting_date": (TODAY - dt.timedelta(days=45)).isoformat(), "set_posting_time": 1,
                "expense_account": acc(company, name_like="Temporary Opening%"), "items": rows, "docstatus": 1})


# ---------- users, roles, permissions ----------
ROLE_SETS = {
    "lab.owner":        ("المالك — كل الصلاحيات", ["System Manager", "Accounts Manager", "Sales Manager", "Purchase Manager",
                                                    "Stock Manager", "Manufacturing Manager", "HR Manager", "Item Manager"], None),
    "lab.gm":           ("المدير العام — بدون إعدادات النظام", ["Accounts Manager", "Sales Manager", "Purchase Manager",
                                                                "Stock Manager", "Manufacturing Manager", "HR Manager"], None),
    "lab.mgr.downtown": ("مدير فرع Downtown — فرعه فقط", ["Sales Manager", "Sales User", "Stock User"],
                         {"Warehouse": f"Downtown Store - {A1}", "Branch": "Downtown Branch", "Company": R1}),
    "lab.cashier.downtown": ("كاشير Downtown — فرعه فقط", ["Sales User", "Accounts User"],
                             {"Warehouse": f"Downtown Store - {A1}", "Branch": "Downtown Branch", "Company": R1}),
    "lab.cashier.mall": ("كاشير Mall — فرعه فقط", ["Sales User", "Accounts User"],
                         {"Warehouse": f"Mall Store - {A1}", "Branch": "Mall Branch", "Company": R1}),
    "lab.accountant":   ("المحاسب", ["Accounts Manager", "Accounts User"], None),
    "lab.store":        ("أمين المخزن", ["Stock User", "Stock Manager", "Item Manager"], None),
    "lab.buyer":        ("المشتريات — يطلب ولا يعتمد", ["Purchase User"], None),
    "lab.hr":           ("الموارد البشرية", ["HR Manager", "HR User"], None),
    "lab.factory":      ("مدير المصنع — شركة المصنع فقط", ["Manufacturing Manager", "Manufacturing User", "Stock User"],
                         {"Company": R2}),
}


@step("users_roles_permissions")
def _():
    roles = {r["name"] for r in get_list("Role", ["name"])}
    for uid, (label, wanted, perms) in ROLE_SETS.items():
        email = f"{uid}@example.com"
        have = [r for r in wanted if r in roles]
        if not exists("User", {"name": email}):
            insert({"doctype": "User", "email": email, "first_name": label.split(" — ")[0], "send_welcome_email": 0,
                    "new_password": USER_PW, "user_type": "System User", "roles": [{"role": r} for r in have]})
        for allow, value in (perms or {}).items():
            if not exists("User Permission", {"user": email, "allow": allow, "for_value": value}):
                insert({"doctype": "User Permission", "user": email, "allow": allow, "for_value": value, "apply_to_all_doctypes": 1})
        missing = sorted(set(wanted) - set(have))
        print(f"USER {email:34s} {label}" + (f"   (roles not in this ERPNext: {', '.join(missing)})" if missing else ""))
    print(f"USER_PASSWORD={USER_PW}")


# ---------- transactions ----------
def cc(company):
    return first("Cost Center", {"company": company, "is_group": 0})


@step("purchases")
def _():
    if exists("Purchase Invoice", {"company": R1, "docstatus": 1}):
        return
    for n, sup in enumerate(SUPPLIERS[:3]):
        items = [{"item_code": c, "qty": random.randint(5, 20), "rate": cost, "warehouse": f"Downtown Store - {A1}"}
                 for c, _, cost, _ in random.sample(ITEMS, 3)]
        d = (TODAY - dt.timedelta(days=30 - n * 7)).isoformat()
        insert({"doctype": "Purchase Invoice", "company": R1, "supplier": sup, "posting_date": d, "set_posting_time": 1,
                "bill_date": d, "due_date": (TODAY + dt.timedelta(days=30)).isoformat(), "update_stock": 1,
                "items": items, "docstatus": 1})


@step("sales_invoices_and_payments")
def _():
    if exists("Sales Invoice", {"company": R1, "docstatus": 1}):
        return
    branches = [(f"Downtown Store - {A1}", "Downtown Branch"), (f"Mall Store - {A1}", "Mall Branch")]
    for n in range(14):
        wh, br = branches[n % 2]
        d = TODAY - dt.timedelta(days=28 - 2 * n)
        items = [{"item_code": c, "qty": random.randint(1, 3), "rate": price, "warehouse": wh}
                 for c, _, _, price in random.sample(ITEMS, random.randint(1, 4))]
        inv = insert({"doctype": "Sales Invoice", "company": R1, "customer": CUSTOMERS[n % len(CUSTOMERS)],
                      "posting_date": d.isoformat(), "set_posting_time": 1, "due_date": (d + dt.timedelta(days=14)).isoformat(),
                      "update_stock": 1, "branch": br, "items": items, "docstatus": 1})
        if n % 3 != 2:  # two thirds paid, one third left as receivables
            pe = call("erpnext.accounts.doctype.payment_entry.payment_entry.get_payment_entry", dt="Sales Invoice", dn=inv["name"])
            pe.update({"reference_no": f"DEMO-{n}", "reference_date": d.isoformat(), "posting_date": d.isoformat(), "docstatus": 1})
            insert(pe)


@step("sales_order_and_quotation_drafts")
def _():
    if exists("Sales Order", {"company": R1}):
        return
    due = (TODAY + dt.timedelta(days=10)).isoformat()
    insert({"doctype": "Quotation", "company": R1, "quotation_to": "Customer", "party_name": "Demo Uniforms LLC",
            "items": [{"item_code": "DEMO-POLO", "qty": 120, "rate": 300}]})
    insert({"doctype": "Sales Order", "company": R1, "customer": "Demo Wholesale Co.", "delivery_date": due,
            "items": [{"item_code": "DEMO-TSH", "qty": 60, "rate": 210, "delivery_date": due,
                       "warehouse": f"Downtown Store - {A1}"}]})


@step("purchase_order_approval_workflow")
def _():
    for s, style in (("Draft", ""), ("Pending Approval", "Warning"), ("Approved", "Success"), ("Rejected", "Danger")):
        ensure("Workflow State", {"name": s}, {"workflow_state_name": s, "style": style})
    for a in ("Submit for Approval", "Approve", "Reject"):
        ensure("Workflow Action Master", {"name": a}, {"workflow_action_name": a})
    if not exists("Workflow", {"name": "Purchase Order Approval (Demo)"}):
        insert({"doctype": "Workflow", "workflow_name": "Purchase Order Approval (Demo)", "document_type": "Purchase Order",
                "is_active": 1, "send_email_alert": 0, "workflow_state_field": "workflow_state",
                "states": [{"state": "Draft", "doc_status": "0", "allow_edit": "Purchase User"},
                           {"state": "Pending Approval", "doc_status": "0", "allow_edit": "Purchase Manager"},
                           {"state": "Approved", "doc_status": "1", "allow_edit": "Purchase Manager"},
                           {"state": "Rejected", "doc_status": "0", "allow_edit": "Purchase Manager"}],
                "transitions": [{"state": "Draft", "action": "Submit for Approval", "next_state": "Pending Approval", "allowed": "Purchase User"},
                                {"state": "Pending Approval", "action": "Approve", "next_state": "Approved", "allowed": "Purchase Manager"},
                                {"state": "Pending Approval", "action": "Reject", "next_state": "Rejected", "allowed": "Purchase Manager"}]})
    if not exists("Purchase Order", {"company": R1}):
        for sup in SUPPLIERS[:2]:
            insert({"doctype": "Purchase Order", "company": R1, "supplier": sup,
                    "schedule_date": (TODAY + dt.timedelta(days=7)).isoformat(),
                    "items": [{"item_code": c, "qty": 30, "rate": cost, "warehouse": f"Mall Store - {A1}",
                               "schedule_date": (TODAY + dt.timedelta(days=7)).isoformat()} for c, _, cost, _ in ITEMS[:3]]})


@step("manufacturing_bom_and_work_order")
def _():
    if not exists("BOM", {"item": "DEMO-SHIRT-MFG", "docstatus": 1}):
        insert({"doctype": "BOM", "item": "DEMO-SHIRT-MFG", "company": R2, "quantity": 1, "is_active": 1, "is_default": 1,
                "items": [{"item_code": "DEMO-FAB", "qty": 1.6}, {"item_code": "DEMO-THR", "qty": 1},
                          {"item_code": "DEMO-BTN", "qty": 1}], "docstatus": 1})
    if not exists("Work Order", {"company": R2}):
        bom = first("BOM", {"item": "DEMO-SHIRT-MFG", "docstatus": 1})
        insert({"doctype": "Work Order", "company": R2, "production_item": "DEMO-SHIRT-MFG", "bom_no": bom, "qty": 50,
                "wip_warehouse": f"Work In Progress - {A2}", "fg_warehouse": f"Finished Goods - {A2}",
                "source_warehouse": f"Stores - {A2}"})


@step("pos_profile")
def _():
    cash = call("frappe.client.get", doctype="Mode of Payment", name="Cash")
    if not any(a.get("company") == R1 for a in cash.get("accounts", [])):
        cash["accounts"] = cash.get("accounts", []) + [{"company": R1, "default_account": acc(R1, account_type="Cash")}]
        r = S.put(f"{URL}/api/resource/Mode of Payment/Cash", json=cash, timeout=120)
        if r.status_code >= 400:
            raise err("cash account", r)
    for name, wh, cashier in (("Downtown POS (Demo)", f"Downtown Store - {A1}", "lab.cashier.downtown"),
                              ("Mall POS (Demo)", f"Mall Store - {A1}", "lab.cashier.mall")):
        if not exists("POS Profile", {"name": name}):
            insert({"doctype": "POS Profile", "name": name, "__newname": name, "company": R1, "warehouse": wh,
                    "selling_price_list": "Standard Selling", "currency": "EGP", "update_stock": 1,
                    "customer": "Ahmed Demo", "write_off_account": acc(R1, root="Expense", name_like="Write Off%"),
                    "write_off_cost_center": cc(R1), "cost_center": cc(R1),
                    "payments": [{"mode_of_payment": "Cash", "default": 1}],
                    "applicable_for_users": [{"user": f"{cashier}@example.com", "default": 1},
                                             {"user": "lab.owner@example.com"}]})


@step("employees")
def _():
    if exists("Employee", {"first_name": ["like", "%Demo%"]}):
        return
    for n, (first_name, gender, company, br) in enumerate([
        ("Hany Demo", "Male", R1, "Downtown Branch"), ("Rana Demo", "Female", R1, "Downtown Branch"),
        ("Omar Demo", "Male", R1, "Mall Branch"), ("Laila Demo", "Female", R1, "Mall Branch"),
        ("Tarek Demo", "Male", R2, None), ("Dina Demo", "Female", R2, None)]):
        doc = {"doctype": "Employee", "first_name": first_name, "gender": gender, "company": company,
               "date_of_birth": f"199{n}-0{n + 1}-15", "date_of_joining": "2025-03-01", "status": "Active"}
        if br:
            doc["branch"] = br
        insert(doc)


ok = sum(1 for _, good in results if good)
print(f"SEED RESULT ok={ok} failed={len(results) - ok} failed_steps={[n for n, good in results if not good]}")
