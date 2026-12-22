DISCOUNTS = {
    "SAVE10": 0.10,
    "SAVE25": 0.25,
}


def add_item(name, price, qty=1, cart=[]):
    cart.append({"name": name, "price": price, "qty": qty})
    return cart


def subtotal(cart):
    return sum(item["price"] * item["qty"] for item in cart)


def total(cart, discount_code=None):
    amount = subtotal(cart)
    if discount_code in DISCOUNTS:
        amount = amount - DISCOUNTS[discount_code]
    return round(amount, 2)
