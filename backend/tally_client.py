"""
Tally Prime XML API Client
Communicates with Tally Prime via its built-in HTTP XML server (default port 9000).

To enable in Tally Prime:
  Gateway of Tally → F12: Configure → Advanced Configuration
  → Enable TallyPrime Server → Set port to 9000
"""

import httpx
import xmltodict
from datetime import date
from typing import Optional
from config import settings


TALLY_HEADERS = {"Content-Type": "application/xml"}


def _tally_date(d: date) -> str:
    """Convert Python date to Tally date format YYYYMMDD."""
    return d.strftime("%Y%m%d")


def _post(xml_body: str) -> dict:
    """Send an XML request to Tally and return parsed dict."""
    with httpx.Client(timeout=30.0) as client:
        response = client.post(
            settings.tally_url,
            content=xml_body.encode("utf-8"),
            headers=TALLY_HEADERS,
        )
        response.raise_for_status()
        return xmltodict.parse(response.text, force_list=("LEDGER", "VOUCHER", "STOCKITEM", "ALLEDGERENTRY"))


def ping() -> bool:
    """Check if Tally is running and reachable."""
    xml = """<ENVELOPE><HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST>
    <TYPE>Collection</TYPE><ID>List of Companies</ID></HEADER>
    <BODY><DESC><STATICVARIABLES><SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
    </STATICVARIABLES><TDL><TDLMESSAGE>
    <COLLECTION NAME="List of Companies" ISMODIFY="No"><TYPE>Company</TYPE>
    <FETCH>Name</FETCH></COLLECTION>
    </TDLMESSAGE></TDL></DESC></BODY></ENVELOPE>"""
    try:
        _post(xml)
        return True
    except Exception:
        return False


def fetch_ledgers(from_date: date, to_date: date) -> list[dict]:
    """Fetch all ledgers with opening and closing balances."""
    xml = f"""<ENVELOPE>
  <HEADER>
    <VERSION>1</VERSION>
    <TALLYREQUEST>Export</TALLYREQUEST>
    <TYPE>Collection</TYPE>
    <ID>Ledger Collection</ID>
  </HEADER>
  <BODY>
    <DESC>
      <STATICVARIABLES>
        <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
        <SVFROMDATE>{_tally_date(from_date)}</SVFROMDATE>
        <SVTODATE>{_tally_date(to_date)}</SVTODATE>
      </STATICVARIABLES>
      <TDL>
        <TDLMESSAGE>
          <COLLECTION NAME="Ledger Collection" ISMODIFY="No" ISFIXED="No" ISOPTION="No" ISINTERNAL="No">
            <TYPE>Ledger</TYPE>
            <FETCH>Name,Parent,OpeningBalance,ClosingBalance</FETCH>
          </COLLECTION>
        </TDLMESSAGE>
      </TDL>
    </DESC>
  </BODY>
</ENVELOPE>"""
    result = _post(xml)
    ledgers = []
    try:
        collection = result.get("ENVELOPE", {}).get("BODY", {}).get("DATA", {}).get("COLLECTION", {})
        raw = collection.get("LEDGER", [])
        if isinstance(raw, dict):
            raw = [raw]
        for item in raw:
            ledgers.append({
                "name": item.get("NAME", {}).get("#text", item.get("NAME", "")),
                "parent": item.get("PARENT", {}).get("#text", item.get("PARENT", "")),
                "opening_balance": _parse_amount(item.get("OPENINGBALANCE", "0")),
                "closing_balance": _parse_amount(item.get("CLOSINGBALANCE", "0")),
            })
    except Exception:
        pass
    return ledgers


def fetch_vouchers(from_date: date, to_date: date) -> list[dict]:
    """Fetch all vouchers (transactions) in a date range."""
    xml = f"""<ENVELOPE>
  <HEADER>
    <VERSION>1</VERSION>
    <TALLYREQUEST>Export</TALLYREQUEST>
    <TYPE>Collection</TYPE>
    <ID>Voucher Collection</ID>
  </HEADER>
  <BODY>
    <DESC>
      <STATICVARIABLES>
        <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
        <SVFROMDATE>{_tally_date(from_date)}</SVFROMDATE>
        <SVTODATE>{_tally_date(to_date)}</SVTODATE>
      </STATICVARIABLES>
      <TDL>
        <TDLMESSAGE>
          <COLLECTION NAME="Voucher Collection" ISMODIFY="No" ISFIXED="No" ISOPTION="No" ISINTERNAL="No">
            <TYPE>Voucher</TYPE>
            <FETCH>Date,VoucherNumber,VoucherTypeName,PartyLedgerName,Amount,Narration,AllLedgerEntries</FETCH>
          </COLLECTION>
        </TDLMESSAGE>
      </TDL>
    </DESC>
  </BODY>
</ENVELOPE>"""
    result = _post(xml)
    vouchers = []
    try:
        collection = result.get("ENVELOPE", {}).get("BODY", {}).get("DATA", {}).get("COLLECTION", {})
        raw = collection.get("VOUCHER", [])
        if isinstance(raw, dict):
            raw = [raw]
        for v in raw:
            entries = []
            all_entries = v.get("ALLEDGERENTRY", [])
            if isinstance(all_entries, dict):
                all_entries = [all_entries]
            for e in all_entries:
                amount_str = e.get("AMOUNT", "0")
                amt = _parse_amount(amount_str)
                entries.append({
                    "ledger_name": e.get("LEDGERNAME", {}).get("#text", e.get("LEDGERNAME", "")),
                    "amount": abs(amt),
                    "is_debit": amt > 0,
                })
            vouchers.append({
                "voucher_number": v.get("VOUCHERNUMBER", ""),
                "voucher_type": v.get("VOUCHERTYPENAME", ""),
                "date": _parse_tally_date(v.get("DATE", "")),
                "party_name": v.get("PARTYLEDGERNAME", ""),
                "narration": v.get("NARRATION", ""),
                "net_amount": abs(_parse_amount(v.get("AMOUNT", "0"))),
                "entries": entries,
            })
    except Exception:
        pass
    return vouchers


def fetch_stock_items(from_date: date, to_date: date) -> list[dict]:
    """Fetch all stock items with quantities and values."""
    xml = f"""<ENVELOPE>
  <HEADER>
    <VERSION>1</VERSION>
    <TALLYREQUEST>Export</TALLYREQUEST>
    <TYPE>Collection</TYPE>
    <ID>Stock Item Collection</ID>
  </HEADER>
  <BODY>
    <DESC>
      <STATICVARIABLES>
        <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
        <SVFROMDATE>{_tally_date(from_date)}</SVFROMDATE>
        <SVTODATE>{_tally_date(to_date)}</SVTODATE>
      </STATICVARIABLES>
      <TDL>
        <TDLMESSAGE>
          <COLLECTION NAME="Stock Item Collection" ISMODIFY="No" ISFIXED="No" ISOPTION="No" ISINTERNAL="No">
            <TYPE>StockItem</TYPE>
            <FETCH>Name,Parent,BaseUnits,OpeningBalance,OpeningValue,ClosingBalance,ClosingValue</FETCH>
          </COLLECTION>
        </TDLMESSAGE>
      </TDL>
    </DESC>
  </BODY>
</ENVELOPE>"""
    result = _post(xml)
    items = []
    try:
        collection = result.get("ENVELOPE", {}).get("BODY", {}).get("DATA", {}).get("COLLECTION", {})
        raw = collection.get("STOCKITEM", [])
        if isinstance(raw, dict):
            raw = [raw]
        for item in raw:
            items.append({
                "name": item.get("NAME", {}).get("#text", item.get("NAME", "")),
                "parent": item.get("PARENT", ""),
                "unit": item.get("BASEUNITS", ""),
                "opening_quantity": _parse_amount(item.get("OPENINGBALANCE", "0")),
                "opening_value": _parse_amount(item.get("OPENINGVALUE", "0")),
                "closing_quantity": _parse_amount(item.get("CLOSINGBALANCE", "0")),
                "closing_value": _parse_amount(item.get("CLOSINGVALUE", "0")),
            })
    except Exception:
        pass
    return items


# ── helpers ──────────────────────────────────────────────────────────────────

def _parse_amount(value) -> float:
    """Parse a Tally amount string like '1,23,456.78 Dr' → float (Dr=+, Cr=-)."""
    if value is None:
        return 0.0
    if isinstance(value, dict):
        value = value.get("#text", "0")
    value = str(value).strip()
    is_cr = value.upper().endswith("CR") or value.upper().endswith(" CR")
    cleaned = value.upper().replace("DR", "").replace("CR", "").replace(",", "").strip()
    try:
        amt = float(cleaned)
    except ValueError:
        return 0.0
    return -amt if is_cr else amt


def _parse_tally_date(value: str) -> Optional[str]:
    """Convert Tally date string YYYYMMDD to ISO format YYYY-MM-DD."""
    if not value or len(value) < 8:
        return None
    try:
        return f"{value[:4]}-{value[4:6]}-{value[6:8]}"
    except Exception:
        return None
