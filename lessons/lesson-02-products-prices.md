# Lesson 2: Products and Prices

**Goal:** define what you sell in Stripe, then read it from your FastAPI app to build a pricing page.

## Concepts

- **Product** = *what* you sell ("Pro Plan"). Name, description, image.
- **Price** = *how much and how often* for a product. One product can have many prices (monthly, yearly, different currencies).
- A price is **immutable**: to change the amount you create a new price and archive the old one. Existing subscribers stay on the old price until you move them.
- Prices have an ID like `price_1Nxyz...`. **Your code and Checkout refer to this ID**, never to the amount.

Types: `recurring` (subscriptions, with `interval` = month or year) and `one_time`.

## Step 1. Create them in the dashboard (test mode)

Dashboard -> Product catalog -> Add product.

1. Product "Pro Plan", recurring price **$10 / month**. Save.
2. On the same product, **Add another price**: **$100 / year**.
3. Optionally a second product "Basic Plan" at $5 / month.

Copy each price ID (`price_...`) from the product page.

> Production teams often create products in code or with Terraform so test and live match. Dashboard is fine for learning.

## Step 2. Store price IDs in config, not scattered in code

Add to `.env` (and a placeholder to `.env.example`):

```
PRICE_PRO_MONTHLY=price_xxx
PRICE_PRO_YEARLY=price_xxx
BASE_URL=http://localhost:3000
```

Why: test mode and live mode have different IDs. Env vars let you swap without code changes.

## Step 3. Add a route that lists active prices

In `app.py`:

```python
@app.get("/prices")
def list_prices():
    prices = stripe.Price.list(active=True, expand=["data.product"], limit=20)
    return [
        {
            "id": p.id,
            "product_name": p.product.name,
            "amount": p.unit_amount / 100,       # Stripe uses the smallest unit (cents)
            "currency": p.currency,
            "interval": p.recurring.interval if p.recurring else None,
        }
        for p in prices.data
    ]
```

Line by line:
- `active=True` skips archived prices.
- `expand=["data.product"]` makes Stripe embed the full product object instead of only its ID, saving a second API call. `data.` is needed because the prices are inside the `data` list.
- `unit_amount` is an integer in the smallest currency unit: 1000 means $10.00. **Never use floats for money.** Divide only for display.
- `p.recurring` is `None` for one-time prices, hence the conditional.

## Step 4. Try it

Open http://localhost:3000/prices (or use `/docs`). You should see your plans.

## Step 5. Your turn (exercise)

Add a tiny static pricing page so users can see plans. Create a `GET /pricing` route that returns an `HTMLResponse` (from `fastapi.responses`) listing each plan with a "Subscribe" button. The button does nothing yet; it will POST to Lesson 3's endpoint.

## Checkpoint

- `/prices` returns your plans.
- Commit: `git add . && git commit -m "Lesson 2: list prices"`

## Quiz yourself

1. Why do we reference a Price ID rather than an amount?
2. You want to raise Pro from $10 to $12. What do you do?
3. Why divide `unit_amount` by 100 only at display time?
