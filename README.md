# Stripe Subscriptions for SaaS (Python + FastAPI)

My learning log for integrating Stripe into any SaaS app. Start with [GUIDE.md](GUIDE.md) for the big picture, then follow the lessons in order.

| Lesson | Topic | Status |
|--------|-------|--------|
| [1](lessons/lesson-01-setup.md) | Setup + first Stripe call | todo |
| [2](lessons/lesson-02-products-prices.md) | Products and Prices | todo |
| [3](lessons/lesson-03-checkout.md) | Checkout Session | todo |
| [4](lessons/lesson-04-webhooks.md) | Webhooks | todo |
| 5 | Persist subscription state | todo |
| 6 | Customer Portal | todo |
| 7 | Edge cases + going live | todo |

## Run

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env     # then put your sk_test_ key in .env
uvicorn app:app --reload --port 3000
```

Use Stripe **test mode** keys only.
