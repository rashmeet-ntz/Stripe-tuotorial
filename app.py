import os
import stripe
from dotenv import load_dotenv
from fastapi import FastAPI

load_dotenv()
stripe.api_key = os.get_env("STRIPE_SECRET_KEY")

app = FastAPI()

@app.get("/health")
def health():
    products = stripe.Product.list(limit=1)
    return {"ok": True, "product_count_sample": len(products.data)}