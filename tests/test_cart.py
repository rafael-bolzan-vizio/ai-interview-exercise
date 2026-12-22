import unittest

from cart import add_item, subtotal, total


class CartTest(unittest.TestCase):
    def test_subtotal_single_cart(self):
        cart = add_item("apple", 1.50, qty=2)
        add_item("bread", 3.00, cart=cart)
        self.assertEqual(subtotal(cart), 6.00)

    def test_new_cart_starts_empty(self):
        cart = add_item("milk", 2.00)
        self.assertEqual(len(cart), 1)

    def test_total_with_discount(self):
        cart = add_item("tv", 100.00, cart=[])
        self.assertEqual(total(cart, "SAVE10"), 90.00)

    def test_discount_code_is_case_insensitive(self):
        cart = add_item("tv", 100.00, cart=[])
        self.assertEqual(total(cart, "save25"), 75.00)

    def test_unknown_discount_code_is_ignored(self):
        cart = add_item("tv", 100.00, cart=[])
        self.assertEqual(total(cart, "BOGUS"), 100.00)


if __name__ == "__main__":
    unittest.main()
