# AI-Assisted Debugging Exercise

A small shopping-cart module with failing tests. Your job is to find and fix the bugs.

**Using AI (Copilot, ChatGPT, Claude, etc.) is expected and encouraged.**

## Setup

Click **Code → Codespaces → Create codespace on main**. No local install needed.

Or run locally with Python 3.9+ (no dependencies).

## Run the tests

```bash
python -m unittest -v
```

## Your task (~30 min)

1. Run the tests and see what fails.
2. Find the root cause of each failure and fix it in `cart.py`.
3. All tests must pass. Do not change the existing tests.
4. Add at least one new test that would have caught one of the bugs.

## Expected behavior

- Each call to `add_item` without a `cart` argument starts a **new, empty** cart.
- Discount codes are **percentages** off the subtotal (`SAVE10` = 10% off).
- Discount codes are **case-insensitive** (`save10` works like `SAVE10`).
- Unknown discount codes are ignored.

## Talk us through it

Please think out loud as you go:
- What you're asking the AI, and why
- Whether you trust its answer, and how you verified it
- The root cause of each bug, in your own words
