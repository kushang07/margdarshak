"""
Compute business analytics from the local SQLite database.
All monetary values are in INR.
"""

from datetime import date, timedelta
from collections import defaultdict
from sqlalchemy.orm import Session
from sqlalchemy import func

from models import Ledger, Voucher, VoucherEntry, StockItem

# Tally groups treated as cash/bank (for cash-flow)
CASH_BANK_PARENTS = {
    "Cash-in-Hand", "Cash In Hand", "Bank Accounts", "Bank OD Accounts", "Bank O/D Accounts"
}
SALES_PARENTS = {"Sales Accounts", "Direct Income", "Indirect Income", "Other Income"}
PURCHASE_PARENTS = {"Purchase Accounts"}
EXPENSE_PARENTS = {"Direct Expenses", "Indirect Expenses", "Manufacturing Expenses"}
DEBTOR_PARENTS = {"Sundry Debtors"}
CREDITOR_PARENTS = {"Sundry Creditors"}


# ── Cash Flow ────────────────────────────────────────────────────────────────

def cash_flow_summary(db: Session, from_date: date, to_date: date) -> dict:
    """Monthly inflows and outflows, net position, and running balance."""

    entries = (
        db.query(VoucherEntry)
        .filter(VoucherEntry.voucher_date >= from_date, VoucherEntry.voucher_date <= to_date)
        .filter(VoucherEntry.ledger_parent.in_(CASH_BANK_PARENTS))
        .all()
    )

    monthly: dict[str, dict] = defaultdict(lambda: {"inflow": 0.0, "outflow": 0.0})
    for e in entries:
        key = e.voucher_date.strftime("%Y-%m")
        if e.is_debit:
            monthly[key]["inflow"] += e.amount
        else:
            monthly[key]["outflow"] += e.amount

    trend = []
    for month in sorted(monthly.keys()):
        d = monthly[month]
        trend.append({
            "month": month,
            "inflow": round(d["inflow"], 2),
            "outflow": round(d["outflow"], 2),
            "net": round(d["inflow"] - d["outflow"], 2),
        })

    total_inflow = sum(t["inflow"] for t in trend)
    total_outflow = sum(t["outflow"] for t in trend)

    # Cash/bank closing balances
    balances = (
        db.query(func.sum(Ledger.closing_balance))
        .filter(Ledger.parent.in_(CASH_BANK_PARENTS))
        .scalar() or 0.0
    )

    return {
        "total_inflow": round(total_inflow, 2),
        "total_outflow": round(total_outflow, 2),
        "net_cash_flow": round(total_inflow - total_outflow, 2),
        "current_balance": round(float(balances), 2),
        "monthly_trend": trend,
    }


# ── Profit & Loss ────────────────────────────────────────────────────────────

def pnl_summary(db: Session, from_date: date, to_date: date) -> dict:
    """Monthly revenue, COGS, expenses, gross & net profit."""

    monthly_revenue: dict[str, float] = defaultdict(float)
    monthly_cogs: dict[str, float] = defaultdict(float)
    monthly_expenses: dict[str, float] = defaultdict(float)

    entries = (
        db.query(VoucherEntry)
        .filter(VoucherEntry.voucher_date >= from_date, VoucherEntry.voucher_date <= to_date)
        .all()
    )

    for e in entries:
        key = e.voucher_date.strftime("%Y-%m")
        parent = e.ledger_parent or ""
        if parent in SALES_PARENTS and not e.is_debit:
            monthly_revenue[key] += e.amount
        elif parent in PURCHASE_PARENTS and e.is_debit:
            monthly_cogs[key] += e.amount
        elif parent in EXPENSE_PARENTS and e.is_debit:
            monthly_expenses[key] += e.amount

    all_months = sorted(set(monthly_revenue) | set(monthly_cogs) | set(monthly_expenses))
    trend = []
    for month in all_months:
        rev = monthly_revenue.get(month, 0)
        cogs = monthly_cogs.get(month, 0)
        exp = monthly_expenses.get(month, 0)
        gross = rev - cogs
        net = gross - exp
        trend.append({
            "month": month,
            "revenue": round(rev, 2),
            "cogs": round(cogs, 2),
            "expenses": round(exp, 2),
            "gross_profit": round(gross, 2),
            "net_profit": round(net, 2),
            "gross_margin_pct": round((gross / rev * 100) if rev else 0, 1),
            "net_margin_pct": round((net / rev * 100) if rev else 0, 1),
        })

    total_rev = sum(t["revenue"] for t in trend)
    total_cogs = sum(t["cogs"] for t in trend)
    total_exp = sum(t["expenses"] for t in trend)
    total_gross = total_rev - total_cogs
    total_net = total_gross - total_exp

    # Expense breakdown
    expense_breakdown = (
        db.query(VoucherEntry.ledger_name, func.sum(VoucherEntry.amount).label("total"))
        .filter(VoucherEntry.voucher_date >= from_date, VoucherEntry.voucher_date <= to_date)
        .filter(VoucherEntry.ledger_parent.in_(EXPENSE_PARENTS))
        .filter(VoucherEntry.is_debit == True)
        .group_by(VoucherEntry.ledger_name)
        .order_by(func.sum(VoucherEntry.amount).desc())
        .all()
    )

    return {
        "total_revenue": round(total_rev, 2),
        "total_cogs": round(total_cogs, 2),
        "total_expenses": round(total_exp, 2),
        "gross_profit": round(total_gross, 2),
        "net_profit": round(total_net, 2),
        "gross_margin_pct": round((total_gross / total_rev * 100) if total_rev else 0, 1),
        "net_margin_pct": round((total_net / total_rev * 100) if total_rev else 0, 1),
        "monthly_trend": trend,
        "expense_breakdown": [{"name": r[0], "amount": round(float(r[1]), 2)} for r in expense_breakdown],
    }


# ── Inventory ────────────────────────────────────────────────────────────────

def inventory_summary(db: Session) -> dict:
    """Stock levels, value, slow-moving items, and top items by value."""

    items = db.query(StockItem).all()
    today = date.today()

    slow_moving_threshold = 30  # days without sale

    stock_list = []
    total_value = 0.0
    slow_count = 0

    for item in items:
        days_since_sale = None
        if item.last_sale_date:
            days_since_sale = (today - item.last_sale_date).days

        is_slow = days_since_sale is not None and days_since_sale > slow_moving_threshold
        if is_slow:
            slow_count += 1

        total_value += item.closing_value or 0

        stock_list.append({
            "name": item.name,
            "group": item.parent,
            "unit": item.unit,
            "quantity": item.closing_quantity,
            "value": round(item.closing_value or 0, 2),
            "days_since_sale": days_since_sale,
            "is_slow_moving": is_slow,
        })

    stock_list.sort(key=lambda x: x["value"], reverse=True)

    # Group by category
    by_group: dict[str, dict] = defaultdict(lambda: {"quantity": 0.0, "value": 0.0, "count": 0})
    for item in stock_list:
        g = item["group"] or "Uncategorized"
        by_group[g]["quantity"] += item["quantity"]
        by_group[g]["value"] += item["value"]
        by_group[g]["count"] += 1

    return {
        "total_items": len(items),
        "total_stock_value": round(total_value, 2),
        "slow_moving_count": slow_count,
        "items": stock_list,
        "by_group": [
            {"group": g, **v} for g, v in sorted(by_group.items(), key=lambda x: -x[1]["value"])
        ],
    }


# ── Customer & Vendor Analytics ──────────────────────────────────────────────

def customer_analytics(db: Session, from_date: date, to_date: date) -> dict:
    """Top customers by sales, outstanding receivables, payment behaviour."""

    # Sales by customer
    sales = (
        db.query(VoucherEntry.party_name, func.sum(VoucherEntry.amount).label("total_sales"))
        .filter(VoucherEntry.voucher_date >= from_date, VoucherEntry.voucher_date <= to_date)
        .filter(VoucherEntry.voucher_type == "Sales")
        .filter(VoucherEntry.is_debit == True)
        .filter(VoucherEntry.party_name != "")
        .group_by(VoucherEntry.party_name)
        .order_by(func.sum(VoucherEntry.amount).desc())
        .all()
    )

    # Receipts by customer
    receipts = (
        db.query(VoucherEntry.party_name, func.sum(VoucherEntry.amount).label("total_received"))
        .filter(VoucherEntry.voucher_date >= from_date, VoucherEntry.voucher_date <= to_date)
        .filter(VoucherEntry.voucher_type == "Receipt")
        .filter(VoucherEntry.is_debit == False)
        .filter(VoucherEntry.party_name != "")
        .group_by(VoucherEntry.party_name)
        .all()
    )
    receipt_map = {r[0]: float(r[1]) for r in receipts}

    # Outstanding from ledger balances
    outstanding_ledgers = (
        db.query(Ledger.name, Ledger.closing_balance)
        .filter(Ledger.parent.in_(DEBTOR_PARENTS))
        .all()
    )
    outstanding_map = {l[0]: float(l[1]) for l in outstanding_ledgers}

    total_outstanding = sum(outstanding_map.values())
    customers = []
    for row in sales:
        name, total = row[0], float(row[1])
        received = receipt_map.get(name, 0)
        outstanding = outstanding_map.get(name, 0)
        customers.append({
            "name": name,
            "total_sales": round(total, 2),
            "total_received": round(received, 2),
            "outstanding": round(outstanding, 2),
            "collection_rate_pct": round((received / total * 100) if total else 0, 1),
        })

    return {
        "total_customers": len(customers),
        "total_sales": round(sum(c["total_sales"] for c in customers), 2),
        "total_outstanding": round(total_outstanding, 2),
        "customers": customers,
    }


def vendor_analytics(db: Session, from_date: date, to_date: date) -> dict:
    """Top vendors by purchases, outstanding payables."""

    # Purchases by vendor
    purchases = (
        db.query(VoucherEntry.party_name, func.sum(VoucherEntry.amount).label("total_purchases"))
        .filter(VoucherEntry.voucher_date >= from_date, VoucherEntry.voucher_date <= to_date)
        .filter(VoucherEntry.voucher_type == "Purchase")
        .filter(VoucherEntry.is_debit == False)
        .filter(VoucherEntry.party_name != "")
        .group_by(VoucherEntry.party_name)
        .order_by(func.sum(VoucherEntry.amount).desc())
        .all()
    )

    # Payments to vendors
    payments = (
        db.query(VoucherEntry.party_name, func.sum(VoucherEntry.amount).label("total_paid"))
        .filter(VoucherEntry.voucher_date >= from_date, VoucherEntry.voucher_date <= to_date)
        .filter(VoucherEntry.voucher_type == "Payment")
        .filter(VoucherEntry.is_debit == False)
        .filter(VoucherEntry.party_name != "")
        .group_by(VoucherEntry.party_name)
        .all()
    )
    payment_map = {r[0]: float(r[1]) for r in payments}

    outstanding_ledgers = (
        db.query(Ledger.name, Ledger.closing_balance)
        .filter(Ledger.parent.in_(CREDITOR_PARENTS))
        .all()
    )
    outstanding_map = {l[0]: abs(float(l[1])) for l in outstanding_ledgers}
    total_outstanding = sum(outstanding_map.values())

    vendors = []
    for row in purchases:
        name, total = row[0], float(row[1])
        paid = payment_map.get(name, 0)
        outstanding = outstanding_map.get(name, 0)
        vendors.append({
            "name": name,
            "total_purchases": round(total, 2),
            "total_paid": round(paid, 2),
            "outstanding": round(outstanding, 2),
        })

    return {
        "total_vendors": len(vendors),
        "total_purchases": round(sum(v["total_purchases"] for v in vendors), 2),
        "total_outstanding": round(total_outstanding, 2),
        "vendors": vendors,
    }


# ── KPI Snapshot ─────────────────────────────────────────────────────────────

def kpi_snapshot_from_data(cf: dict, pnl: dict, inv: dict, cust: dict, vend: dict, db: Session) -> dict:
    """Derive KPI summary from already-computed analytics — zero extra DB queries."""
    from models import SyncLog
    last_sync = db.query(SyncLog).order_by(SyncLog.completed_at.desc()).first()
    return {
        "revenue": pnl["total_revenue"],
        "net_profit": pnl["net_profit"],
        "net_margin_pct": pnl["net_margin_pct"],
        "cash_balance": cf["current_balance"],
        "net_cash_flow": cf["net_cash_flow"],
        "receivables": cust["total_outstanding"],
        "payables": vend["total_outstanding"],
        "stock_value": inv["total_stock_value"],
        "slow_moving_items": inv["slow_moving_count"],
        "last_sync": last_sync.completed_at.isoformat() if last_sync and last_sync.completed_at else None,
    }


def kpi_snapshot(db: Session, from_date: date, to_date: date) -> dict:
    """High-level KPIs — computes all sub-queries once."""
    cf = cash_flow_summary(db, from_date, to_date)
    pnl = pnl_summary(db, from_date, to_date)
    inv = inventory_summary(db)
    cust = customer_analytics(db, from_date, to_date)
    vend = vendor_analytics(db, from_date, to_date)
    return kpi_snapshot_from_data(cf, pnl, inv, cust, vend, db)
