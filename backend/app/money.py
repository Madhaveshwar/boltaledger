"""Money helpers.

All amounts are stored and calculated as integer paise (1 rupee = 100 paise) so that no
floating-point rounding can ever creep into a ledger balance.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from .errors import bad_request

MAX_RUPEES = 10_000_000  # 1 crore: a sanity ceiling for a single entry in a small shop ledger


def to_paise(value: object, *, allow_negative: bool = False, field: str = "amount") -> int:
    """Convert a rupee value (int/str/Decimal/float) to integer paise, strictly validated."""
    if isinstance(value, bool) or value is None:
        raise bad_request("Enter a valid amount.", fields={field: "Enter a valid amount."})
    try:
        dec = Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, ValueError):
        raise bad_request("Enter a valid amount.", fields={field: "Enter a valid amount."})
    if not dec.is_finite():
        raise bad_request("Enter a valid amount.", fields={field: "Enter a valid amount."})
    if abs(dec) > MAX_RUPEES * 10:  # reject absurd magnitudes (e.g. 1e400) before any quantize arithmetic
        msg = "That amount is too large. The limit for one entry is ₹1,00,00,000."
        raise bad_request(msg, fields={field: msg})
    if dec != dec.quantize(Decimal("0.01")):
        msg = "Use at most two decimal places."
        raise bad_request(msg, fields={field: msg})
    if dec == 0:
        raise bad_request("Amount must be more than zero.", fields={field: "Amount must be more than zero."})
    if dec < 0 and not allow_negative:
        raise bad_request("Amount must be more than zero.", fields={field: "Amount must be more than zero."})
    if abs(dec) > MAX_RUPEES:
        msg = "That amount is too large. The limit for one entry is ₹1,00,00,000."
        raise bad_request(msg, fields={field: msg})
    return int((dec * 100).to_integral_value())


def inr(paise: int, *, with_symbol: bool = True) -> str:
    """Format paise using Indian digit grouping: 1234567 paise -> ₹12,345.67 (drops .00)."""
    sign = "-" if paise < 0 else ""
    paise = abs(int(paise))
    rupees, rem = divmod(paise, 100)
    s = str(rupees)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    out = s if rem == 0 else f"{s}.{rem:02d}"
    return f"{sign}{'₹' if with_symbol else ''}{out}"
