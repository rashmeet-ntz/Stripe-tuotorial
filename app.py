import os
import stripe
from dotenv import load_dotenv
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse, HTMLResponse

load_dotenv()
stripe.api_key = os.getenv("STRIPE_SECRET_KEY")
WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET")

BASE_URL = os.getenv("BASE_URL","http://localhost:3000")

FAKE_USER = {
    "id": 1,
    "email": "test@example.com",
    "stripe_customer_id": None,
    "subscription_id": None,
    "subscription_status": "none",   # none | active | past_due | canceled ...
    "price_id": None,
}

# Event IDs we've already handled (Stripe can deliver the same event twice).
PROCESSED_EVENTS = set()

# Price IDs we allow users to buy (set in .env). Filter out unset ones.
ALLOWED_PRICES = {
    pid for pid in (os.getenv("PRICE_PRO_MONTHLY"), os.getenv("PRICE_PRO_YEARLY")) if pid
}

app = FastAPI()

# This endpoint is used to check if stripe connection is working properly.
@app.get("/health")
def health():
    products = stripe.Product.list(limit=1)
    return {"ok": True, "product_count_sample": len(products.data)}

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

@app.post("/create-checkout-session")
def create_checkout_session(price_id: str = Form(...)):
    # 0. Never trust the browser: only allow price IDs we know about
    if price_id not in ALLOWED_PRICES:
        raise HTTPException(status_code=400, detail="Invalid price")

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

@app.get("/pricing", response_class=HTMLResponse)
def pricing():
    prices = stripe.Price.list(active=True, expand=["data.product"], limit=20)
    cards = ""
    for p in prices.data:
        if not p.recurring:
            continue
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

# ---------------------------------------------------------------- Webhooks ---

def update_user_from_subscription(sub):
    """Copy the facts we care about from a Stripe Subscription onto our user."""
    # With a real DB you'd look the user up by sub["customer"]. We have one user.
    if sub["customer"] != FAKE_USER["stripe_customer_id"]:
        print("Webhook for unknown customer", sub["customer"])
        return
    FAKE_USER["subscription_id"] = sub["id"]
    FAKE_USER["subscription_status"] = sub["status"]
    FAKE_USER["price_id"] = sub["items"]["data"][0]["price"]["id"]


@app.post("/webhook")
async def stripe_webhook(request: Request):
    # 1. Raw bytes: the signature is computed over the exact body Stripe sent.
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")

    # 2. Verify the event really came from Stripe.
    try:
        event = stripe.Webhook.construct_event(payload, sig_header, WEBHOOK_SECRET)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid payload")
    except stripe.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid signature")

    # 3. Idempotency: skip events we've already processed.
    if event["id"] in PROCESSED_EVENTS:
        return {"received": True, "duplicate": True}

    # 4. Route by event type.
    etype = event["type"]
    obj = event["data"]["object"]

    if etype == "checkout.session.completed":
        # Payment page finished. Fetch the subscription it created.
        if obj.get("subscription"):
            sub = stripe.Subscription.retrieve(obj["subscription"])
            update_user_from_subscription(sub)

    elif etype in ("customer.subscription.created", "customer.subscription.updated"):
        update_user_from_subscription(obj)

    elif etype == "customer.subscription.deleted":
        update_user_from_subscription(obj)   # status becomes "canceled"

    elif etype == "invoice.payment_failed":
        print("Payment failed for customer", obj.get("customer"))
        # Subscription status will flip to past_due via subscription.updated.

    else:
        print("Unhandled event type", etype)

    PROCESSED_EVENTS.add(event["id"])
    # 5. Reply 2xx quickly. Non-2xx makes Stripe retry for up to 3 days.
    return {"received": True}


@app.get("/me")
def me():
    """Debug endpoint: what does our app currently believe about the user?"""
    return FAKE_USER


@app.get("/premium")
def premium():
    """Example of gating a feature by subscription state (set by webhooks)."""
    if FAKE_USER["subscription_status"] not in ("active", "trialing"):
        raise HTTPException(status_code=402, detail="Subscription required")
    return {"message": "Welcome to the premium area"}
