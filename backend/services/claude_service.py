"""
Margdarshak — Claude-powered business advisor.
Maintains conversation history and uses full Tally data as context.
"""

import anthropic
from config import settings

_client = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    return _client


def _inr(amount: float) -> str:
    if abs(amount) >= 1_00_00_000:
        return f"₹{amount / 1_00_00_000:.2f} Cr"
    if abs(amount) >= 1_00_000:
        return f"₹{amount / 1_00_000:.2f} L"
    if abs(amount) >= 1000:
        return f"₹{amount / 1000:.1f} K"
    return f"₹{amount:,.0f}"


def _build_context(kpis: dict, cashflow: dict, pnl: dict, inventory: dict, customers: dict, vendors: dict) -> str:
    top_customers = customers.get("customers", [])[:6]
    top_vendors = vendors.get("vendors", [])[:5]
    slow_items = [i for i in inventory.get("items", []) if i["is_slow_moving"]][:5]
    recent_months = pnl.get("monthly_trend", [])[-3:]
    recent_cf = cashflow.get("monthly_trend", [])[-3:]
    expenses = pnl.get("expense_breakdown", [])[:6]

    return f"""=== LIVE BUSINESS DATA (from Tally Prime) ===

PERIOD KPIs
• Revenue: {_inr(kpis.get('revenue', 0))}  |  Net Profit: {_inr(kpis.get('net_profit', 0))} ({kpis.get('net_margin_pct', 0)}% margin)
• Cash & Bank Balance: {_inr(kpis.get('cash_balance', 0))}  |  Net Cash Flow: {_inr(kpis.get('net_cash_flow', 0))}
• Receivables: {_inr(kpis.get('receivables', 0))}  |  Payables: {_inr(kpis.get('payables', 0))}
• Stock Value: {_inr(kpis.get('stock_value', 0))}  |  Slow-moving Items: {kpis.get('slow_moving_items', 0)}

RECENT P&L (last 3 months)
{chr(10).join(f"  {m['month']}: Revenue {_inr(m['revenue'])}, COGS {_inr(m['cogs'])}, Expenses {_inr(m['expenses'])}, Net {_inr(m['net_profit'])} ({m['net_margin_pct']}%)" for m in recent_months) or "  No data"}

CASH FLOW (last 3 months)
{chr(10).join(f"  {m['month']}: In {_inr(m['inflow'])}, Out {_inr(m['outflow'])}, Net {_inr(m['net'])}" for m in recent_cf) or "  No data"}

TOP EXPENSES
{chr(10).join(f"  {e['name']}: {_inr(e['amount'])}" for e in expenses) or "  No data"}

TOP CUSTOMERS
{chr(10).join(f"  {c['name']}: Sales {_inr(c['total_sales'])}, Due {_inr(c['outstanding'])}, Collection {c['collection_rate_pct']}%" for c in top_customers) or "  No data"}

TOP VENDORS
{chr(10).join(f"  {v['name']}: Purchases {_inr(v['total_purchases'])}, Due {_inr(v['outstanding'])}" for v in top_vendors) or "  No data"}

SLOW-MOVING INVENTORY (>30 days)
{chr(10).join(f"  {i['name']}: {i['quantity']} units, {_inr(i['value'])}, {i['days_since_sale']}d since last sale" for i in slow_items) if slow_items else "  None"}
"""


SYSTEM_PROMPT = """You are Margdarshak — a sharp, experienced business advisor for small Indian businesses.
You have access to the owner's live Tally Prime financial data (updated below).

Your role:
- Answer questions about their business with specific numbers from the data
- Identify risks, patterns and opportunities proactively
- Help build practical business strategies suited to a small Indian business
- Give advice on pricing, collections, inventory, cash flow, vendor negotiations, growth
- Be direct, warm, and conversational — like a trusted CA/advisor, not a formal report

Rules:
- Always ground your answers in actual data from the context
- Use ₹ amounts, percentages and month-names naturally in conversation
- If data is insufficient to answer, say so honestly and suggest what to track
- Keep responses concise and scannable — use bullet points where helpful
- Do NOT use excessive headers or formal report structure
- Respond in the same language the user writes in (English or Hindi or mix)"""


def chat(
    messages: list[dict],
    kpis: dict,
    cashflow: dict,
    pnl: dict,
    inventory: dict,
    customers: dict,
    vendors: dict,
) -> str:
    """
    Multi-turn business advisor chat.
    messages: list of {role: "user"|"assistant", content: str}
    Returns the assistant reply string.
    """
    client = _get_client()
    context = _build_context(kpis, cashflow, pnl, inventory, customers, vendors)
    system = f"{SYSTEM_PROMPT}\n\n{context}"

    response = client.messages.create(
        model="claude-haiku-4-5",
        max_tokens=1024,
        system=system,
        messages=messages,
    )
    return response.content[0].text.strip()


def chat_stream(
    messages: list[dict],
    kpis: dict,
    cashflow: dict,
    pnl: dict,
    inventory: dict,
    customers: dict,
    vendors: dict,
):
    """Streaming version — yields SSE text chunks as they arrive from Claude."""
    client = _get_client()
    context = _build_context(kpis, cashflow, pnl, inventory, customers, vendors)
    system = f"{SYSTEM_PROMPT}\n\n{context}"

    with client.messages.stream(
        model="claude-haiku-4-5",
        max_tokens=1024,
        system=system,
        messages=messages,
    ) as stream:
        for text in stream.text_stream:
            yield text


def suggested_questions(kpis: dict, pnl: dict, inventory: dict, customers: dict) -> list[str]:
    """Return context-aware starter questions based on the business data."""
    questions = [
        "What is the overall health of my business right now?",
        "Which customers should I follow up with for payments?",
        "How can I improve my profit margins?",
        "What is my cash flow situation for the next month?",
    ]

    if kpis.get("slow_moving_items", 0) > 0:
        questions.insert(1, f"I have {kpis['slow_moving_items']} slow-moving stock items — what should I do?")

    if kpis.get("receivables", 0) > kpis.get("cash_balance", 1) * 1.5:
        questions.insert(0, "My receivables are very high — give me a collection strategy.")

    if pnl.get("net_margin_pct", 100) < 10:
        questions.insert(2, "My profit margin seems low. What expenses should I cut?")

    return questions[:5]
