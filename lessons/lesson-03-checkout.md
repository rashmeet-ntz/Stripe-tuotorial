# Lesson 3: Checkout Session

**Goal:** user clicks Subscribe -> lands on Stripe's hosted payment page -> pays with a test card -> comes back to your site.

## Concepts

- A **Checkout Session** is a one-time, expiring payment page that your server creates through the API. You get back `session.url`; you redirect the browser there.
- `mode="subscription"` creates a recurring subscription. (`"payment"` is for one-time purchases.)
- Stripe collects the card, handles 3D Secure, receipts and errors. You touch no card data, which keeps you out of heavy PCI scope.
- **The success redirect is cosmetic.** A user can land on `/success` without paying (typing the URL) or pay and never reach it (closed tab). Access is granted in Lesson 4 via webhooks.

## Step 1. Customers

A Stripe **Customer** represents your user inside Stripe. Subscriptions, invoices and the portal all hang off it.

Rule: one of your users = one Stripe Customer. Store `stripe_customer_id` in your DB.

If you pass `customer_email` to Checkout, Stripe creates a customer for you. Fine for learning, and the webhook later tells you the new customer ID. For real apps, create the customer yourself first (Step 3 below) so you control the mapping.

## Step 2. Add imports and a fake user

We have no login yet, so pretend there is one logged-in user. At the top of `app.py`:

```python
from fastapi import FastAPI, Form
from fastapi.responses import RedirectResponse, HTMLResponse

BASE_URL = os.getenv("BASE_URL", "http://localhost:3000")

# Temporary stand-in for a real DB and login. Replaced in Lesson 5.
FAKE_USER = {"id": 1, "email": "test@example.com", "stripe_customer_id": None}
```

You also need `pip install python-multipart` because FastAPI needs it to read HTML form fields (`Form`). Then `pip freeze > requirements.txt`.

## Step 3. The checkout endpoint

```python
@app.post("/create-checkout-session")
def create_checkout_session(price_id: str = Form(...)):
    # 1. Make sure this user has a Stripe customer
    if not FAKE_USER["stripe_customer_id"]:
        customer = stripe.Customer.create(
            email=FAKE_USER["email"],
            metadata={"user_id": str(FAKE_USER["id"])},
        )
        FAKE_USER["stripe_customer_id"] = customer.id

    # 2. Create the Checkout Session
    session = stripe.checkout.Session.create(
        mode="subscription",
        customer=FAKE_USER["stripe_customer_id"],
        line_items=[{"price": price_id, "quantity": 1}],
        success_url=f"{BASE_URL}/success?session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{BASE_URL}/pricing",
        client_reference_id=str(FAKE_USER["id"]),
    )

    # 3. Send the browser to Stripe
    return RedirectResponse(session.url, status_code=303)
```

Line by line:
- `Form(...)` reads `price_id` from the submitted HTML form. `...` means required.
- `metadata` is your own key/value labels on any Stripe object. Putting your user ID there lets you find your user from a webhook later.
- `{{CHECKOUT_SESSION_ID}}` is a literal placeholder. The doubled braces escape the f-string, so Stripe receives `{CHECKOUT_SESSION_ID}` and fills in the real ID.
- `client_reference_id` is another way to carry your user ID through to the webhook.
- `303 See Other` makes the browser switch from POST to GET when it follows the redirect. It is the right code here.

### Security point you must understand

We accept `price_id` from the browser. A user could tamper with it and send **any** price ID from your account. Real apps validate against an allowlist:

```python
ALLOWED_PRICES = {os.getenv("PRICE_PRO_MONTHLY"), os.getenv("PRICE_PRO_YEARLY")}
...
if price_id not in ALLOWED_PRICES:
    raise HTTPException(status_code=400, detail="Invalid price")
```

(Import `HTTPException` from `fastapi`.) Add this at the top of the endpoint. Never trust amounts or price IDs coming from the client.

## Step 4. Pricing page, success and cancel pages

```python
@app.get("/pricing", response_class=HTMLResponse)
def pricing():
    prices = stripe.Price.list(active=True, expand=["data.product"], limit=20)
    cards = ""
    for p in prices.data:
        cards += f"""
        <form method="post" action="/create-checkout-session" style="margin:1rem 0">
          <b>{p.product.name}</b> - ${p.unit_amount / 100} / {p.recurring.interval}
          <input type="hidden" name="price_id" value="{p.id}">
          <button type="submit">Subscribe</button>
        </form>"""
    return f"<h1>Pricing</h1>{cards}"

@app.get("/success", response_class=HTMLResponse)
def success(session_id: str):
    return "<h1>Thanks! Your payment is being confirmed.</h1><a href='/pricing'>Back</a>"
```

Note the wording on the success page: "being confirmed", not "you're subscribed". The webhook confirms.

## Step 5. Test it

1. Restart uvicorn, open http://localhost:3000/pricing, click Subscribe.
2. On the Stripe page use test card **4242 4242 4242 4242**, any future expiry, any CVC, any ZIP.
3. You land on `/success`.
4. In the dashboard (test mode) check Customers and Subscriptions. Your subscription should be there with status `active`.

Other test cards: `4000 0000 0000 0002` (declined), `4000 0025 0000 3155` (requires 3D Secure).

## Checkpoint

- You can subscribe with the test card and see the subscription in the dashboard.
- Commit: `git add . && git commit -m "Lesson 3: checkout session"`

## Know the limits (this leads to Lesson 4)

Right now your app **has no idea** the payment succeeded. If the user closes the tab before `/success`, you never find out. Webhooks fix that.

## Quiz yourself

1. Why is `/success` not a safe place to unlock features?
2. What is the difference between `client_reference_id` and `metadata`?
3. What attack does the `ALLOWED_PRICES` check prevent?
