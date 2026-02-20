from sqlalchemy import Column, String, Float, DateTime, Integer, Boolean, Text, Date
from sqlalchemy.sql import func
from database import Base


class Ledger(Base):
    __tablename__ = "ledgers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    parent = Column(String, index=True)          # Group (e.g., "Sundry Debtors")
    group_category = Column(String, index=True)  # asset/liability/income/expense/cash/bank/customer/vendor
    opening_balance = Column(Float, default=0.0)
    closing_balance = Column(Float, default=0.0)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class Voucher(Base):
    __tablename__ = "vouchers"

    id = Column(Integer, primary_key=True, index=True)
    voucher_number = Column(String, index=True)
    voucher_type = Column(String, index=True)    # Sales, Purchase, Receipt, Payment, Journal
    date = Column(Date, index=True)
    party_name = Column(String, index=True)
    narration = Column(Text, default="")
    net_amount = Column(Float, default=0.0)
    created_at = Column(DateTime, server_default=func.now())


class VoucherEntry(Base):
    __tablename__ = "voucher_entries"

    id = Column(Integer, primary_key=True, index=True)
    voucher_number = Column(String, index=True)
    voucher_date = Column(Date, index=True)
    voucher_type = Column(String, index=True)
    ledger_name = Column(String, index=True)
    ledger_parent = Column(String)
    amount = Column(Float, default=0.0)      # positive = debit, negative = credit
    is_debit = Column(Boolean, default=True)
    party_name = Column(String, index=True)


class StockItem(Base):
    __tablename__ = "stock_items"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    parent = Column(String)          # Stock group
    unit = Column(String, default="")
    opening_quantity = Column(Float, default=0.0)
    opening_value = Column(Float, default=0.0)
    closing_quantity = Column(Float, default=0.0)
    closing_value = Column(Float, default=0.0)
    last_sale_date = Column(Date, nullable=True)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class SyncLog(Base):
    __tablename__ = "sync_logs"

    id = Column(Integer, primary_key=True, index=True)
    sync_type = Column(String)       # full / incremental
    status = Column(String)          # success / failed
    records_synced = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, server_default=func.now())
    completed_at = Column(DateTime, nullable=True)
    from_date = Column(Date, nullable=True)
    to_date = Column(Date, nullable=True)
