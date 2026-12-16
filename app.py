import os
import stripe
from dotenv import load_dotenv
from fastapi import FastAPI

load_dotenv()
stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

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