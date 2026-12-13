"""Plain-text rendering of a Receipt."""

from .money import format_cents


def render(receipt):
    """The receipt as text, one item per line, every line ending with "\\n":

        2 x Widget @ 3.50 = 7.00
        Subtotal: 7.00
        Shipping: 4.95
        Tax: 2.39
        Total: 14.34

    The Shipping line appears only when shipping was charged (shipping_cents > 0); Tax is the
    line tax plus the shipping tax. An empty cart renders only Subtotal, Tax and Total.
    """
    out = []
    for lt in receipt.lines:
        text = (f"{lt.qty} x {lt.name} @ {format_cents(lt.unit_cents)}"
                f" = {format_cents(lt.gross_cents)}")
        if lt.discount_cents:
            text += f" (-{format_cents(lt.discount_cents)})"
        out.append(text)
    out.append(f"Subtotal: {format_cents(receipt.subtotal_cents)}")
    if receipt.discount_cents:
        out.append(f"Discounts: -{format_cents(receipt.discount_cents)}")
        for name, cents in receipt.applied:
            out.append(f"  {name}: -{format_cents(cents)}")
    if receipt.shipping_cents:
        out.append(f"Shipping: {format_cents(receipt.shipping_cents)}")
    out.append(f"Tax: {format_cents(receipt.tax_cents + receipt.shipping_tax_cents)}")
    out.append(f"Total: {format_cents(receipt.total_cents)}")
    return "".join(line + "\n" for line in out)
