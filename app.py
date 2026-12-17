import os
import stripe
from dotenv import load_dotenv
from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import RedirectResponse, HTMLResponse

load_dotenv()
stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

BASE_URL = os.getenv("BASE_URL","http://localhost:3000")

FAKE_USER = {"id": 1, "email": "test@example.com", "stripe_customer_id": None}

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