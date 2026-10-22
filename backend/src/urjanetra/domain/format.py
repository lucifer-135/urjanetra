"""Indian number formatting: the last three digits, then groups of two (2,22,800 and ₹3,40,000)."""

from decimal import ROUND_HALF_UP, Decimal


def format_number_in(value: float, decimals: int = 0) -> str:
    """A number in Indian grouping, rounded half up to `decimals` places."""
    rounded = Decimal(str(value)).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    sign = "-" if rounded < 0 else ""
    whole, _, fraction = f"{abs(rounded):f}".partition(".")
    if len(whole) > 3:
        head, groups = whole[:-3], [whole[-3:]]
        while head:
            groups.insert(0, head[-2:])
            head = head[:-2]
        whole = ",".join(groups)
    return sign + whole + (f".{fraction}" if decimals > 0 else "")


def format_inr(value: float) -> str:
    """Whole rupees in Indian grouping: ₹3,40,000."""
    text = format_number_in(value)
    return f"-₹{text[1:]}" if text.startswith("-") else f"₹{text}"
