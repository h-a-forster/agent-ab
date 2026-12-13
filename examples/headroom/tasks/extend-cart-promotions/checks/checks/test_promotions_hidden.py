import unittest

from cartcalc import (AmountOff, Bundle, BuyXGetY, Cart, Catalog, PercentOff, Product, Shipping,
                      TaxTable, allocate, format_cents, parse_price, price, render, round_half_up)


def catalog():
    return Catalog([
        Product("W1", "Widget", 350),
        Product("G1", "Gadget", 1000),
        Product("C1", "Cable", 199),
        Product("B1", "Book", 1299, category="books", tax_class="reduced"),
        Product("B2", "Novel", 799, category="books", tax_class="reduced"),
        Product("F1", "Bread", 245, category="food", tax_class="zero"),
        Product("P5", "Pin", 5),
        Product("Z0", "Freebie", 0),
    ])


def cart(*items, codes=()):
    c = Cart()
    for sku, qty in items:
        c.add(sku, qty)
    for code in codes:
        c.add_code(code)
    return c


def discounts(receipt):
    return {lt.sku: lt.discount_cents for lt in receipt.lines}


class Invariants:
    def check_invariants(self, receipt):
        for lt in receipt.lines:
            self.assertEqual(lt.gross_cents, lt.qty * lt.unit_cents)
            self.assertTrue(0 <= lt.discount_cents <= lt.gross_cents)
            self.assertEqual(lt.net_cents, lt.gross_cents - lt.discount_cents)
            self.assertEqual(lt.total_cents, lt.net_cents + lt.tax_cents)
        self.assertEqual(receipt.subtotal_cents, sum(lt.gross_cents for lt in receipt.lines))
        self.assertEqual(receipt.discount_cents, sum(lt.discount_cents for lt in receipt.lines))
        self.assertEqual(receipt.discount_cents, sum(c for _, c in receipt.applied))
        self.assertEqual(receipt.tax_cents, sum(lt.tax_cents for lt in receipt.lines))
        self.assertEqual(receipt.total_cents,
                         receipt.subtotal_cents - receipt.discount_cents + receipt.tax_cents
                         + receipt.shipping_cents + receipt.shipping_tax_cents)


# ---------------------------------------------------------------------------------------------
# Existing behaviour
# ---------------------------------------------------------------------------------------------


class Existing(unittest.TestCase, Invariants):
    def test_money(self):
        self.assertEqual(parse_price("12.3"), 1230)
        self.assertEqual(format_cents(5), "0.05")
        self.assertEqual(round_half_up(5, 10), 1)
        self.assertEqual(round_half_up(14, 10), 1)
        self.assertEqual(round_half_up(25, 10), 3)

    def test_cart_order(self):
        c = Cart()
        c.add("W1")
        c.add("B1", 2)
        c.add("W1", 3)
        self.assertEqual([(l.sku, l.qty) for l in c.lines], [("W1", 4), ("B1", 2)])
        c.remove("W1")
        c.add("W1")
        self.assertEqual([l.sku for l in c.lines], ["B1", "W1"])
        c.set_qty("B1", 0)
        self.assertEqual([l.sku for l in c.lines], ["W1"])

    def test_price(self):
        r = price(cart(("W1", 2), ("B1", 1), ("F1", 3)), catalog())
        self.assertEqual([lt.tax_cents for lt in r.lines], [140, 65, 0])
        self.assertEqual(r.subtotal_cents, 700 + 1299 + 735)
        self.assertEqual(r.total_cents, 2734 + 205)
        self.assertEqual(r.discount_cents, 0)
        self.assertEqual(r.applied, [])
        self.assertEqual(r.unused_codes, [])
        self.check_invariants(r)

    def test_custom_rates(self):
        r = price(cart(("W1", 3)), catalog(),
                  TaxTable({"standard": 1750, "reduced": 0, "zero": 0}))
        self.assertEqual(r.tax_cents, 184)

    def test_render(self):
        self.assertEqual(render(price(cart(("W1", 2)), catalog())),
                         "2 x Widget @ 3.50 = 7.00\nSubtotal: 7.00\nTax: 1.40\nTotal: 8.40\n")
        self.assertEqual(render(price(Cart(), catalog())),
                         "Subtotal: 0.00\nTax: 0.00\nTotal: 0.00\n")

    def test_shipping(self):
        c = cart(("W1", 2))
        r = price(c, catalog(), shipping=Shipping(495, free_over_cents=1000))
        self.assertEqual((r.shipping_cents, r.shipping_tax_cents), (495, 99))
        self.assertEqual(r.total_cents, 700 + 140 + 495 + 99)
        self.assertIn("Shipping: 4.95\nTax: 2.39\n", render(r))
        c.add("W1", 1)
        r = price(c, catalog(), shipping=Shipping(495, free_over_cents=1000))
        self.assertEqual(r.shipping_cents, 0)
        self.assertEqual(price(Cart(), catalog(), shipping=Shipping(495)).shipping_cents, 0)

    def test_unknown_sku(self):
        with self.assertRaises(KeyError):
            price(cart(("XX", 1)), catalog())


# ---------------------------------------------------------------------------------------------
# API (1-4)
# ---------------------------------------------------------------------------------------------


class Api(unittest.TestCase, Invariants):
    def test_validation(self):
        bad = [
            lambda: PercentOff("", 10),
            lambda: PercentOff(None, 10),
            lambda: PercentOff("p", 0),
            lambda: PercentOff("p", 101),
            lambda: PercentOff("p", 10.0),
            lambda: PercentOff("p", True),
            lambda: PercentOff("p", 10, code="   "),
            lambda: Bundle("b", {}, 100),
            lambda: Bundle("b", {"W1": 0}, 100),
            lambda: Bundle("b", {"W1": 1}, -1),
            lambda: Bundle("b", {"W1": 1.5}, 100),
            lambda: BuyXGetY("x", "W1", 0, 1),
            lambda: BuyXGetY("x", "W1", 1, 0),
            lambda: AmountOff("a", 0),
            lambda: AmountOff("a", 100, min_subtotal_cents=-1),
            lambda: AmountOff("a", 100, code=""),
        ]
        for i, make in enumerate(bad):
            with self.subTest(i=i):
                with self.assertRaises(ValueError):
                    make()
        Bundle("b", {"W1": 1}, 0)
        AmountOff("a", 1, 0, "X", True)
        PercentOff("p", 100, ["W1"], "books", "C")
        BuyXGetY("x", "W1", 1, 1, code="Y")

    def test_codes_on_cart(self):
        c = Cart()
        c.add_code(" save10 ")
        c.add_code("Vip")
        c.add_code("SAVE10")
        self.assertEqual(c.codes, ("SAVE10", "VIP"))
        with self.assertRaises(ValueError):
            c.add_code("  ")
        c.remove_code("vip ")
        self.assertEqual(c.codes, ("SAVE10",))
        with self.assertRaises(KeyError):
            c.remove_code("VIP")

    def test_code_activation(self):
        promos = [PercentOff("Ten", 10, code="Save10")]
        r = price(cart(("W1", 2)), catalog(), promotions=promos)
        self.assertEqual(r.discount_cents, 0)
        self.assertEqual(r.applied, [])
        r = price(cart(("W1", 2), codes=[" save10"]), catalog(), promotions=promos)
        self.assertEqual(r.discount_cents, 70)
        self.assertEqual(r.applied, [("Ten", 70)])
        self.assertEqual(r.unused_codes, [])
        self.check_invariants(r)

    def test_unused_codes(self):
        promos = [PercentOff("Ten", 10, code="TEN"), AmountOff("Off", 5000, code="BIG")]
        r = price(cart(("W1", 2), codes=["zeta", "big", "alpha", "ten"]), catalog(),
                  promotions=promos)
        self.assertEqual(r.unused_codes, ["ALPHA", "ZETA"])
        # BIG is "used" even though it gave a discount only up to the net
        self.assertEqual(r.applied, [("Ten", 70), ("Off", 630)])
        r = price(cart(("W1", 1), codes=["x"]), catalog())
        self.assertEqual(r.unused_codes, ["X"])

    def test_allocate(self):
        self.assertEqual(allocate(10, [1, 1, 1]), [4, 3, 3])
        self.assertEqual(allocate(100, [1, 2, 3]), [17, 33, 50])
        self.assertEqual(allocate(3, [2, 1, 1, 2]), [1, 1, 0, 1])
        self.assertEqual(allocate(1, [5, 5]), [1, 0])
        self.assertEqual(allocate(5, [0, 3, 2]), [0, 3, 2])
        self.assertEqual(allocate(400, [700, 1000]), [165, 235])
        self.assertEqual(allocate(400, [1000, 700]), [235, 165])
        self.assertEqual(allocate(0, [0, 0]), [0, 0])
        self.assertEqual(allocate(0, [3, 4]), [0, 0])
        with self.assertRaises(ValueError):
            allocate(1, [0, 0])


# ---------------------------------------------------------------------------------------------
# Phases (5-12)
# ---------------------------------------------------------------------------------------------


class Bundles(unittest.TestCase, Invariants):
    def test_bundle_sets_and_allocation(self):
        promos = [Bundle("Kit", {"W1": 2, "G1": 1}, 1500)]
        r = price(cart(("W1", 5), ("G1", 2)), catalog(), promotions=promos)
        self.assertEqual(discounts(r), {"W1": 165, "G1": 235})
        self.assertEqual(r.applied, [("Kit", 400)])
        self.check_invariants(r)
        r = price(cart(("G1", 2), ("W1", 5)), catalog(), promotions=promos)
        self.assertEqual(discounts(r), {"W1": 165, "G1": 235})

    def test_bundle_allocation_cart_order_breaks_ties(self):
        # a 1-cent saving over two equal weights: the earlier cart line gets it
        cat = Catalog([Product("W1", "Widget", 350), Product("W2", "Wodget", 350),
                       Product("C1", "Cable", 199)])
        promos = [Bundle("Pair", {"W1": 1, "W2": 1}, 699)]
        r = price(cart(("W2", 1), ("W1", 1)), cat, promotions=promos)
        self.assertEqual(discounts(r), {"W2": 1, "W1": 0})
        r = price(cart(("W1", 1), ("W2", 1)), cat, promotions=promos)
        self.assertEqual(discounts(r), {"W1": 1, "W2": 0})
        # unequal weights: the largest remainder wins whatever the order
        promos = [Bundle("Twins", {"W1": 1, "C1": 2}, 747)]
        r = price(cart(("W1", 1), ("C1", 2)), cat, promotions=promos)
        self.assertEqual(discounts(r), {"C1": 1, "W1": 0})

    def test_bundle_needs_every_sku_and_a_saving(self):
        r = price(cart(("W1", 4)), catalog(),
                  promotions=[Bundle("Kit", {"W1": 2, "G1": 1}, 1500)])
        self.assertEqual(r.applied, [])
        r = price(cart(("W1", 1), ("G1", 1)), catalog(),
                  promotions=[Bundle("Kit", {"W1": 2, "G1": 1}, 1500)])
        self.assertEqual(r.applied, [])
        # not cheaper: nothing applied and nothing consumed
        promos = [Bundle("Bad", {"W1": 1, "C1": 1}, 549), BuyXGetY("C3", "C1", 2, 1)]
        r = price(cart(("W1", 3), ("C1", 3)), catalog(), promotions=promos)
        self.assertEqual(r.applied, [("C3", 199)])

    def test_bundles_greedy_in_list_order(self):
        k1 = Bundle("K1", {"W1": 2}, 600)
        k2 = Bundle("K2", {"W1": 1, "G1": 1}, 1200)
        r = price(cart(("W1", 2), ("G1", 1)), catalog(), promotions=[k1, k2])
        self.assertEqual(r.applied, [("K1", 100)])
        r = price(cart(("W1", 2), ("G1", 1)), catalog(), promotions=[k2, k1])
        self.assertEqual(r.applied, [("K2", 150)])
        r = price(cart(("W1", 3), ("G1", 1)), catalog(), promotions=[k1, k2])
        self.assertEqual(r.applied, [("K1", 100), ("K2", 150)])
        self.check_invariants(r)


class BuyGet(unittest.TestCase, Invariants):
    def test_groups(self):
        r = price(cart(("C1", 7)), catalog(), promotions=[BuyXGetY("3for2", "C1", 2, 1)])
        self.assertEqual(r.applied, [("3for2", 398)])
        r = price(cart(("C1", 9)), catalog(), promotions=[BuyXGetY("B2G2", "C1", 2, 2)])
        self.assertEqual(r.applied, [("B2G2", 796)])
        r = price(cart(("C1", 2)), catalog(), promotions=[BuyXGetY("3for2", "C1", 2, 1)])
        self.assertEqual(r.applied, [])
        r = price(cart(("W1", 9)), catalog(), promotions=[BuyXGetY("3for2", "C1", 2, 1)])
        self.assertEqual(r.applied, [])
        self.check_invariants(r)

    def test_after_bundle_consumption(self):
        promos = [BuyXGetY("3for2", "C1", 2, 1), Bundle("Plug", {"W1": 1, "C1": 2}, 600)]
        # bundle first (phase 1): 2 sets use 4 cables -> 2 left, no 3for2 group
        r = price(cart(("W1", 2), ("C1", 6)), catalog(), promotions=promos)
        self.assertEqual(r.applied, [("Plug", 296)])
        r = price(cart(("W1", 2), ("C1", 7)), catalog(), promotions=promos)
        self.assertEqual(r.applied, [("Plug", 296), ("3for2", 199)])
        self.check_invariants(r)

    def test_two_offers_same_sku(self):
        promos = [BuyXGetY("A", "C1", 1, 1), BuyXGetY("B", "C1", 2, 1)]
        r = price(cart(("C1", 5)), catalog(), promotions=promos)
        # A: 2 groups of 2 -> 2 free, 1 left -> B nothing
        self.assertEqual(r.applied, [("A", 398)])


class Percent(unittest.TestCase, Invariants):
    def test_rounding_half_up(self):
        r = price(cart(("F1", 1)), catalog(), promotions=[PercentOff("Ten", 10)])
        self.assertEqual(discounts(r), {"F1": 25})   # 24.5 -> 25
        r = price(cart(("C1", 3)), catalog(), promotions=[PercentOff("Ten", 10)])
        self.assertEqual(discounts(r), {"C1": 60})   # 59.7 -> 60, per line not per unit

    def test_best_offer_only(self):
        promos = [PercentOff("All10", 10), PercentOff("Books25", 25, category="books")]
        r = price(cart(("B1", 1), ("W1", 1)), catalog(), promotions=promos)
        self.assertEqual(discounts(r), {"B1": 325, "W1": 35})
        self.assertEqual(r.applied, [("All10", 35), ("Books25", 325)])
        self.check_invariants(r)

    def test_ties_go_to_earlier_promotion(self):
        promos = [PercentOff("Ten", 10), PercentOff("Eleven", 11)]
        r = price(cart(("P5", 1)), catalog(), promotions=promos)   # 0.5 -> 1 and 0.55 -> 1
        self.assertEqual(r.applied, [("Ten", 1)])
        promos = [PercentOff("A", 20), PercentOff("B", 20)]
        r = price(cart(("W1", 1)), catalog(), promotions=promos)
        self.assertEqual(r.applied, [("A", 70)])

    def test_matching(self):
        promo = PercentOff("Mix", 50, skus=["W1"], category="food")
        r = price(cart(("W1", 1), ("F1", 2), ("G1", 1)), catalog(), promotions=[promo])
        self.assertEqual(discounts(r), {"W1": 175, "F1": 245, "G1": 0})
        promo = PercentOff("Some", 50, skus={"G1", "B2"})
        r = price(cart(("W1", 1), ("B2", 1), ("G1", 1)), catalog(), promotions=[promo])
        self.assertEqual(discounts(r), {"W1": 0, "B2": 400, "G1": 500})

    def test_only_available_units(self):
        promos = [PercentOff("Ten", 10), BuyXGetY("3for2", "C1", 2, 1)]
        r = price(cart(("C1", 7)), catalog(), promotions=promos)
        self.assertEqual(r.applied, [("3for2", 398), ("Ten", 20)])
        promos = [PercentOff("Half", 50), Bundle("Pair", {"G1": 2}, 1500)]
        r = price(cart(("G1", 2)), catalog(), promotions=promos)
        self.assertEqual(r.applied, [("Pair", 500)])
        r = price(cart(("Z0", 3)), catalog(), promotions=[PercentOff("Half", 50)])
        self.assertEqual(r.applied, [])


class Amount(unittest.TestCase, Invariants):
    def test_allocation_by_net_and_cap(self):
        r = price(cart(("W1", 1), ("G1", 1), ("C1", 1)), catalog(),
                  promotions=[AmountOff("Off", 100)])
        # nets 350, 1000, 199 (total 1549)
        self.assertEqual(discounts(r), {"W1": 23, "G1": 64, "C1": 13})
        r = price(cart(("W1", 2)), catalog(), promotions=[AmountOff("Big", 10000),
                                                          AmountOff("More", 50)])
        self.assertEqual(r.applied, [("Big", 700)])
        self.assertEqual(r.lines[0].net_cents, 0)
        self.assertEqual(r.tax_cents, 0)
        self.check_invariants(r)

    def test_min_subtotal_uses_current_net(self):
        promos = [AmountOff("Min", 100, min_subtotal_cents=500), PercentOff("Half", 50)]
        r = price(cart(("W1", 2)), catalog(), promotions=promos)
        self.assertEqual(r.applied, [("Half", 350)])
        promos = [AmountOff("A", 300), AmountOff("B", 100, min_subtotal_cents=500)]
        r = price(cart(("W1", 2)), catalog(), promotions=promos)
        self.assertEqual(r.applied, [("A", 300)])
        promos = [AmountOff("A", 200), AmountOff("B", 100, min_subtotal_cents=500)]
        r = price(cart(("W1", 2)), catalog(), promotions=promos)
        self.assertEqual(r.applied, [("A", 200), ("B", 100)])
        promos = [AmountOff("Exact", 100, min_subtotal_cents=700)]
        r = price(cart(("W1", 2)), catalog(), promotions=promos)
        self.assertEqual(r.applied, [("Exact", 100)])

    def test_stacking_allocates_on_current_nets(self):
        promos = [AmountOff("A", 100), AmountOff("B", 100)]
        r = price(cart(("W1", 1), ("C1", 1)), catalog(), promotions=promos)
        # A over 350/199: 63.75 -> 63, 36.25 -> 36, +1 to W1 -> 64, 36; nets 286, 163
        # B over 286/163: 63.69 -> 63, 36.30 -> 36, +1 to W1 -> 64, 36
        self.assertEqual(discounts(r), {"W1": 128, "C1": 72})

    def test_exclusive(self):
        ex = AmountOff("Ex", 100, exclusive=True)
        r = price(cart(("W1", 2)), catalog(), promotions=[ex])
        self.assertEqual(r.applied, [("Ex", 100)])
        r = price(cart(("W1", 2), ("C1", 1)), catalog(),
                  promotions=[ex, PercentOff("Cab", 10, skus=["C1"])])
        self.assertEqual(r.applied, [("Cab", 20)])
        r = price(cart(("W1", 2)), catalog(), promotions=[AmountOff("A", 100), ex])
        self.assertEqual(r.applied, [("A", 100), ("Ex", 100)])
        # a percent-off that offers 0 gives no discount, so the exclusive one still applies
        r = price(cart(("W1", 2), ("Z0", 1)), catalog(),
                  promotions=[PercentOff("Free", 50, skus=["Z0"]), ex])
        self.assertEqual(r.applied, [("Ex", 100)])


class Whole(unittest.TestCase, Invariants):
    PROMOS = [
        PercentOff("Books25", 25, category="books"),
        AmountOff("Take5", 500, min_subtotal_cents=3000),
        Bundle("Kit", {"W1": 2, "G1": 1}, 1500),
        BuyXGetY("Cables3for2", "C1", 2, 1),
        PercentOff("All10", 10),
    ]

    def big(self):
        return cart(("W1", 5), ("G1", 2), ("C1", 7), ("B1", 1), ("F1", 1))

    def test_full_scenario(self):
        r = price(self.big(), catalog(), promotions=self.PROMOS)
        self.assertEqual(r.applied, [("Kit", 400), ("Cables3for2", 398), ("Books25", 325),
                                     ("All10", 80), ("Take5", 500)])
        self.assertEqual(discounts(r), {"W1": 341, "G1": 396, "C1": 507, "B1": 414, "F1": 45})
        self.assertEqual([lt.tax_cents for lt in r.lines], [282, 321, 177, 44, 0])
        self.assertEqual((r.subtotal_cents, r.discount_cents, r.tax_cents, r.total_cents),
                         (6687, 1703, 824, 5808))
        self.check_invariants(r)

    def test_shipping_after_discounts(self):
        ship = Shipping(495, free_over_cents=5000)
        r = price(self.big(), catalog(), shipping=ship)
        self.assertEqual(r.shipping_cents, 0)
        r = price(self.big(), catalog(), shipping=ship, promotions=self.PROMOS)
        self.assertEqual((r.shipping_cents, r.shipping_tax_cents, r.total_cents),
                         (495, 99, 6402))
        self.check_invariants(r)

    def test_render(self):
        r = price(self.big(), catalog(), shipping=Shipping(495, free_over_cents=5000),
                  promotions=self.PROMOS)
        self.assertEqual(render(r), "".join(line + "\n" for line in [
            "5 x Widget @ 3.50 = 17.50 (-3.41)",
            "2 x Gadget @ 10.00 = 20.00 (-3.96)",
            "7 x Cable @ 1.99 = 13.93 (-5.07)",
            "1 x Book @ 12.99 = 12.99 (-4.14)",
            "1 x Bread @ 2.45 = 2.45 (-0.45)",
            "Subtotal: 66.87",
            "Discounts: -17.03",
            "  Kit: -4.00",
            "  Cables3for2: -3.98",
            "  Books25: -3.25",
            "  All10: -0.80",
            "  Take5: -5.00",
            "Shipping: 4.95",
            "Tax: 9.23",
            "Total: 64.02",
        ]))

    def test_render_no_discount_line_when_zero(self):
        r = price(cart(("W1", 1), ("C1", 1)), catalog(),
                  promotions=[PercentOff("Cab", 10, skus=["C1"])])
        self.assertEqual(render(r), "".join(line + "\n" for line in [
            "1 x Widget @ 3.50 = 3.50",
            "1 x Cable @ 1.99 = 1.99 (-0.20)",
            "Subtotal: 5.49",
            "Discounts: -0.20",
            "  Cab: -0.20",
            "Tax: 1.06",
            "Total: 6.35",
        ]))
        r = price(cart(("W1", 1)), catalog(), promotions=[PercentOff("Cab", 10, skus=["C1"])])
        self.assertEqual(render(r), "1 x Widget @ 3.50 = 3.50\nSubtotal: 3.50\nTax: 0.70\n"
                                    "Total: 4.20\n")

    def test_promotion_order_in_argument_does_not_change_phases(self):
        r1 = price(self.big(), catalog(), promotions=self.PROMOS)
        r2 = price(self.big(), catalog(), promotions=list(reversed(self.PROMOS)))
        self.assertEqual(discounts(r1), discounts(r2))
        self.assertEqual([n for n, _ in r2.applied],
                         ["Kit", "Cables3for2", "All10", "Books25", "Take5"])

    def test_promotions_accepts_tuple_and_empty(self):
        r = price(self.big(), catalog(), promotions=tuple(self.PROMOS))
        self.assertEqual(r.discount_cents, 1703)
        r = price(self.big(), catalog(), promotions=[])
        self.assertEqual(r.discount_cents, 0)
        self.assertEqual(r.total_cents, price(self.big(), catalog()).total_cents)


if __name__ == "__main__":
    unittest.main()
