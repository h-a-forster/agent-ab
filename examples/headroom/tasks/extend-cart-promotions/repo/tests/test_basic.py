import unittest

from cartcalc import (Cart, Catalog, Product, Shipping, TaxTable, format_cents, parse_price,
                      price, render, round_half_up)


def catalog():
    return Catalog([
        Product("W1", "Widget", 350),
        Product("B1", "Book", 1299, category="books", tax_class="reduced"),
        Product("F1", "Bread", 245, category="food", tax_class="zero"),
    ])


class Basics(unittest.TestCase):
    def test_money(self):
        self.assertEqual(parse_price("12.3"), 1230)
        self.assertEqual(format_cents(5), "0.05")
        self.assertEqual(round_half_up(5, 10), 1)
        self.assertEqual(round_half_up(14, 10), 1)

    def test_cart_order(self):
        cart = Cart()
        cart.add("W1")
        cart.add("B1", 2)
        cart.add("W1", 3)
        self.assertEqual([(l.sku, l.qty) for l in cart.lines], [("W1", 4), ("B1", 2)])
        cart.remove("W1")
        cart.add("W1")
        self.assertEqual([l.sku for l in cart.lines], ["B1", "W1"])

    def test_price(self):
        cart = Cart()
        cart.add("W1", 2)
        cart.add("B1")
        cart.add("F1", 3)
        receipt = price(cart, catalog())
        self.assertEqual([lt.tax_cents for lt in receipt.lines], [140, 65, 0])
        self.assertEqual(receipt.subtotal_cents, 700 + 1299 + 735)
        self.assertEqual(receipt.total_cents, 2734 + 205)
        self.assertEqual(receipt.discount_cents, 0)

    def test_custom_rates(self):
        cart = Cart()
        cart.add("W1", 3)
        receipt = price(cart, catalog(), TaxTable({"standard": 1750, "reduced": 0, "zero": 0}))
        self.assertEqual(receipt.tax_cents, 184)  # 1050 * 0.175 = 183.75

    def test_render(self):
        cart = Cart()
        cart.add("W1", 2)
        self.assertEqual(render(price(cart, catalog())),
                         "2 x Widget @ 3.50 = 7.00\nSubtotal: 7.00\nTax: 1.40\nTotal: 8.40\n")

    def test_shipping(self):
        cart = Cart()
        cart.add("W1", 2)
        receipt = price(cart, catalog(), shipping=Shipping(495, free_over_cents=1000))
        self.assertEqual((receipt.shipping_cents, receipt.shipping_tax_cents), (495, 99))
        self.assertEqual(receipt.total_cents, 700 + 140 + 495 + 99)
        self.assertIn("Shipping: 4.95\nTax: 2.39\n", render(receipt))
        cart.add("W1", 1)
        receipt = price(cart, catalog(), shipping=Shipping(495, free_over_cents=1000))
        self.assertEqual(receipt.shipping_cents, 0)
        self.assertEqual(price(Cart(), catalog(), shipping=Shipping(495)).shipping_cents, 0)


if __name__ == "__main__":
    unittest.main()
