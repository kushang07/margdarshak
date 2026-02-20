"""
Orchestrates data sync from Tally Prime → SQLite.
Also exposes demo-data generation so the platform works without a live Tally instance.
"""

import random
from datetime import date, timedelta, datetime
from typing import Optional
from sqlalchemy.orm import Session

import tally_client
from models import Ledger, Voucher, VoucherEntry, StockItem, SyncLog

# ── Tally group → internal category mapping ─────────────────────────────────

CASH_GROUPS = {"Cash-in-Hand", "Cash In Hand"}
BANK_GROUPS = {"Bank Accounts", "Bank OD Accounts", "Bank O/D Accounts"}
SALES_GROUPS = {"Sales Accounts"}
PURCHASE_GROUPS = {"Purchase Accounts"}
INCOME_GROUPS = {"Direct Income", "Indirect Income", "Other Income"}
EXPENSE_GROUPS = {"Direct Expenses", "Indirect Expenses", "Manufacturing Expenses"}
DEBTOR_GROUPS = {"Sundry Debtors"}
CREDITOR_GROUPS = {"Sundry Creditors"}
ASSET_GROUPS = {"Fixed Assets", "Investments", "Loans & Advances (Asset)", "Current Assets", "Deposits (Asset)"}
LIABILITY_GROUPS = {"Loans (Liability)", "Current Liabilities", "Duties & Taxes", "Provisions", "Capital Account", "Reserves & Surplus"}


def _categorize(parent: str) -> str:
    if parent in CASH_GROUPS:
        return "cash"
    if parent in BANK_GROUPS:
        return "bank"
    if parent in SALES_GROUPS:
        return "income"
    if parent in PURCHASE_GROUPS:
        return "expense"
    if parent in INCOME_GROUPS:
        return "income"
    if parent in EXPENSE_GROUPS:
        return "expense"
    if parent in DEBTOR_GROUPS:
        return "customer"
    if parent in CREDITOR_GROUPS:
        return "vendor"
    if parent in ASSET_GROUPS:
        return "asset"
    if parent in LIABILITY_GROUPS:
        return "liability"
    return "other"


# ── Sync from real Tally ─────────────────────────────────────────────────────

def sync_from_tally(db: Session, from_date: date, to_date: date) -> dict:
    log = SyncLog(sync_type="full", status="running", from_date=from_date, to_date=to_date)
    db.add(log)
    db.commit()

    try:
        records = 0

        # Ledgers
        ledgers = tally_client.fetch_ledgers(from_date, to_date)
        for l in ledgers:
            existing = db.query(Ledger).filter(Ledger.name == l["name"]).first()
            category = _categorize(l["parent"])
            if existing:
                existing.parent = l["parent"]
                existing.group_category = category
                existing.opening_balance = l["opening_balance"]
                existing.closing_balance = l["closing_balance"]
            else:
                db.add(Ledger(
                    name=l["name"], parent=l["parent"],
                    group_category=category,
                    opening_balance=l["opening_balance"],
                    closing_balance=l["closing_balance"],
                ))
            records += 1

        # Vouchers + entries
        # First clear existing range to avoid duplicates
        db.query(VoucherEntry).filter(
            VoucherEntry.voucher_date >= from_date,
            VoucherEntry.voucher_date <= to_date
        ).delete()
        db.query(Voucher).filter(
            Voucher.date >= from_date,
            Voucher.date <= to_date
        ).delete()

        ledger_map = {l["name"]: l["parent"] for l in ledgers}

        vouchers = tally_client.fetch_vouchers(from_date, to_date)
        for v in vouchers:
            vd = date.fromisoformat(v["date"]) if v["date"] else from_date
            db.add(Voucher(
                voucher_number=v["voucher_number"],
                voucher_type=v["voucher_type"],
                date=vd,
                party_name=v["party_name"],
                narration=v["narration"],
                net_amount=v["net_amount"],
            ))
            for e in v["entries"]:
                db.add(VoucherEntry(
                    voucher_number=v["voucher_number"],
                    voucher_date=vd,
                    voucher_type=v["voucher_type"],
                    ledger_name=e["ledger_name"],
                    ledger_parent=ledger_map.get(e["ledger_name"], ""),
                    amount=e["amount"],
                    is_debit=e["is_debit"],
                    party_name=v["party_name"],
                ))
            records += 1

        # Stock Items
        stock_items = tally_client.fetch_stock_items(from_date, to_date)
        for s in stock_items:
            existing = db.query(StockItem).filter(StockItem.name == s["name"]).first()
            if existing:
                existing.parent = s["parent"]
                existing.unit = s["unit"]
                existing.opening_quantity = s["opening_quantity"]
                existing.opening_value = s["opening_value"]
                existing.closing_quantity = s["closing_quantity"]
                existing.closing_value = s["closing_value"]
            else:
                db.add(StockItem(**s))
            records += 1

        db.commit()
        log.status = "success"
        log.records_synced = records
        log.completed_at = datetime.utcnow()
        db.commit()
        return {"status": "success", "records_synced": records}

    except Exception as e:
        db.rollback()
        log.status = "failed"
        log.error_message = str(e)
        log.completed_at = datetime.utcnow()
        db.commit()
        raise


# ── Demo Data Seed ───────────────────────────────────────────────────────────

DEMO_CUSTOMERS = ["Rajesh Enterprises", "Sunita Traders", "Metro Retail Pvt Ltd",
                  "Galaxy Distributors", "Pioneer Stores", "Bharat Wholesale",
                  "Kalyan & Co", "Shree Ganesh Trading"]

DEMO_VENDORS = ["Anand Suppliers", "Supreme Raw Materials", "National Imports",
                "Hindustan Distributors", "Modi Industries", "Excel Goods"]

DEMO_PRODUCTS = [
    ("Laptop Model A", "Electronics", "Nos"),
    ("Laptop Model B", "Electronics", "Nos"),
    ("Office Chair", "Furniture", "Nos"),
    ("Printer XL", "Electronics", "Nos"),
    ("A4 Paper Ream", "Stationery", "Box"),
    ("Pen Pack", "Stationery", "Pack"),
    ("Monitor 24\"", "Electronics", "Nos"),
    ("USB Hub", "Electronics", "Nos"),
    ("Desk Lamp", "Furniture", "Nos"),
    ("Filing Cabinet", "Furniture", "Nos"),
]

DEMO_EXPENSES = [
    ("Rent", "Indirect Expenses"),
    ("Salaries", "Indirect Expenses"),
    ("Electricity", "Indirect Expenses"),
    ("Internet Charges", "Indirect Expenses"),
    ("Office Supplies", "Direct Expenses"),
    ("Freight Outward", "Direct Expenses"),
    ("Repairs & Maintenance", "Indirect Expenses"),
    ("Advertisement", "Indirect Expenses"),
]


def seed_demo_data(db: Session):
    """Populate the database with 12 months of realistic demo data."""
    today = date.today()
    start = date(today.year - 1, today.month, 1)

    # Clear existing data
    for Model in (VoucherEntry, Voucher, StockItem, Ledger, SyncLog):
        db.query(Model).delete()
    db.commit()

    # ── Ledgers ──────────────────────────────────────────────────────────────
    cash_ledger = Ledger(name="Cash", parent="Cash-in-Hand", group_category="cash",
                         opening_balance=50000, closing_balance=80000)
    bank_ledger = Ledger(name="HDFC Bank A/c", parent="Bank Accounts", group_category="bank",
                         opening_balance=200000, closing_balance=350000)
    sales_ledger = Ledger(name="Sales", parent="Sales Accounts", group_category="income",
                          opening_balance=0, closing_balance=2500000)
    purchase_ledger = Ledger(name="Purchases", parent="Purchase Accounts", group_category="expense",
                             opening_balance=0, closing_balance=1500000)
    db.add_all([cash_ledger, bank_ledger, sales_ledger, purchase_ledger])

    for name, parent in DEMO_EXPENSES:
        db.add(Ledger(name=name, parent=parent, group_category="expense",
                      opening_balance=0, closing_balance=random.randint(10000, 80000)))

    customer_ledgers = {}
    for c in DEMO_CUSTOMERS:
        bal = random.randint(5000, 80000)
        l = Ledger(name=c, parent="Sundry Debtors", group_category="customer",
                   opening_balance=0, closing_balance=bal)
        db.add(l)
        customer_ledgers[c] = bal

    vendor_ledgers = {}
    for v in DEMO_VENDORS:
        bal = random.randint(10000, 120000)
        l = Ledger(name=v, parent="Sundry Creditors", group_category="vendor",
                   opening_balance=0, closing_balance=bal)
        db.add(l)
        vendor_ledgers[v] = bal

    db.commit()

    # ── Stock Items ──────────────────────────────────────────────────────────
    for pname, pgroup, unit in DEMO_PRODUCTS:
        oq = random.randint(5, 50)
        ov = oq * random.randint(500, 8000)
        cq = random.randint(2, 40)
        cv = cq * random.randint(500, 8000)
        last_sale = today - timedelta(days=random.randint(1, 90))
        db.add(StockItem(
            name=pname, parent=pgroup, unit=unit,
            opening_quantity=oq, opening_value=ov,
            closing_quantity=cq, closing_value=cv,
            last_sale_date=last_sale,
        ))
    db.commit()

    # ── Vouchers ─────────────────────────────────────────────────────────────
    voucher_num = 1
    current = start

    while current <= today:
        # Sales (1-3 per day on weekdays)
        if current.weekday() < 6:
            num_sales = random.choices([0, 1, 2, 3], weights=[20, 40, 30, 10])[0]
            for _ in range(num_sales):
                party = random.choice(DEMO_CUSTOMERS)
                amount = round(random.uniform(5000, 80000), 2)
                vn = f"SL/{voucher_num:05d}"
                db.add(Voucher(
                    voucher_number=vn, voucher_type="Sales",
                    date=current, party_name=party,
                    narration="Sales Invoice", net_amount=amount
                ))
                db.add(VoucherEntry(voucher_number=vn, voucher_date=current,
                                    voucher_type="Sales", ledger_name=party,
                                    ledger_parent="Sundry Debtors",
                                    amount=amount, is_debit=True, party_name=party))
                db.add(VoucherEntry(voucher_number=vn, voucher_date=current,
                                    voucher_type="Sales", ledger_name="Sales",
                                    ledger_parent="Sales Accounts",
                                    amount=amount, is_debit=False, party_name=party))
                voucher_num += 1

        # Purchases (2-4 per week)
        if current.weekday() in (1, 3):
            party = random.choice(DEMO_VENDORS)
            amount = round(random.uniform(20000, 150000), 2)
            vn = f"PU/{voucher_num:05d}"
            db.add(Voucher(
                voucher_number=vn, voucher_type="Purchase",
                date=current, party_name=party,
                narration="Purchase Invoice", net_amount=amount
            ))
            db.add(VoucherEntry(voucher_number=vn, voucher_date=current,
                                voucher_type="Purchase", ledger_name="Purchases",
                                ledger_parent="Purchase Accounts",
                                amount=amount, is_debit=True, party_name=party))
            db.add(VoucherEntry(voucher_number=vn, voucher_date=current,
                                voucher_type="Purchase", ledger_name=party,
                                ledger_parent="Sundry Creditors",
                                amount=amount, is_debit=False, party_name=party))
            voucher_num += 1

        # Monthly expenses on 1st of month
        if current.day == 1:
            for exp_name, exp_group in DEMO_EXPENSES:
                base = {"Rent": 35000, "Salaries": 120000, "Electricity": 8000,
                        "Internet Charges": 2500, "Office Supplies": 3000,
                        "Freight Outward": 5000, "Repairs & Maintenance": 4000,
                        "Advertisement": 10000}.get(exp_name, 5000)
                amount = round(base * random.uniform(0.9, 1.15), 2)
                vn = f"EX/{voucher_num:05d}"
                db.add(Voucher(
                    voucher_number=vn, voucher_type="Payment",
                    date=current, party_name="",
                    narration=f"{exp_name} - {current.strftime('%b %Y')}",
                    net_amount=amount
                ))
                db.add(VoucherEntry(voucher_number=vn, voucher_date=current,
                                    voucher_type="Payment", ledger_name=exp_name,
                                    ledger_parent=exp_group,
                                    amount=amount, is_debit=True, party_name=""))
                db.add(VoucherEntry(voucher_number=vn, voucher_date=current,
                                    voucher_type="Payment", ledger_name="HDFC Bank A/c",
                                    ledger_parent="Bank Accounts",
                                    amount=amount, is_debit=False, party_name=""))
                voucher_num += 1

        # Receipts from customers (scattered)
        if current.day in (10, 20, 28) and random.random() > 0.3:
            party = random.choice(DEMO_CUSTOMERS)
            amount = round(random.uniform(10000, 60000), 2)
            vn = f"RC/{voucher_num:05d}"
            db.add(Voucher(
                voucher_number=vn, voucher_type="Receipt",
                date=current, party_name=party,
                narration="Payment received", net_amount=amount
            ))
            db.add(VoucherEntry(voucher_number=vn, voucher_date=current,
                                voucher_type="Receipt", ledger_name="HDFC Bank A/c",
                                ledger_parent="Bank Accounts",
                                amount=amount, is_debit=True, party_name=party))
            db.add(VoucherEntry(voucher_number=vn, voucher_date=current,
                                voucher_type="Receipt", ledger_name=party,
                                ledger_parent="Sundry Debtors",
                                amount=amount, is_debit=False, party_name=party))
            voucher_num += 1

        current += timedelta(days=1)

    db.commit()
    return {"status": "demo_seeded", "records": voucher_num}
