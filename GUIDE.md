# Stripe for SaaS: Learn by Building

Stack: Python + FastAPI (backend) + plain HTML (frontend). Stripe concepts are identical in any language; only the SDK syntax changes.

## The mental model (read this first)

A SaaS subscription has 4 moving parts:

1. **Product + Price** (in Stripe): what you sell, and how much and how often.
2. **Checkout Session**: your server asks Stripe for a hosted payment page URL, then redirects the user there. Stripe handles cards, 3D Secure and tax. You never touch card numbers.
3. **Webhooks**: Stripe calls YOUR server when something happens (payment succeeded, subscription cancelled). **This is the source of truth.** The redirect back to your site is not trustworthy, because users can close the tab or fake the URL.
4. **Customer Portal**: a Stripe-hosted page where users update their card, cancel or switch plans. You build none of it.

Your database needs just: `user.stripeCustomerId`, `user.subscriptionStatus`, `user.priceId`, `user.currentPeriodEnd`.

```
User clicks Subscribe -> your server creates Checkout Session -> redirect to Stripe
   -> user pays -> Stripe redirects to /success (just UI)
   -> Stripe POSTs webhook to your server -> you update DB (real access control)
```

## Roadmap (do one lesson at a time)

| # | Lesson | You will learn |
|---|--------|----------------|
| 1 | Setup + test keys | Stripe account, API keys, env vars, SDK |
| 2 | Products and Prices | Create a recurring plan in the dashboard |
| 3 | Checkout Session | `POST /create-checkout-session`, redirect |
| 4 | Webhooks | Stripe CLI, signature verification, raw request body (`await request.body()`) |
| 5 | Persist subscription state | Mapping events to your DB, gating features |
| 6 | Customer Portal | Cancel / update card / change plan |
| 7 | Edge cases | Failed payments, idempotency, trials, going live |

---

## Lesson 1: Setup (you do this)

**Goal:** a running FastAPI server that can talk to Stripe in test mode.

1. Create a free account at https://dashboard.stripe.com/register. Stay in **Test mode** (toggle top right). No real money moves.
2. Dashboard -> Developers -> API keys. Copy the **Secret key** (`sk_test_...`). The publishable key is only needed for client-side Stripe.js, which Checkout redirect doesn't need.
3. In this folder run:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install fastapi "uvicorn[standard]" stripe python-dotenv
   ```
4. Create `.env` (never commit it; add it to `.gitignore`):
   ```
   STRIPE_SECRET_KEY=sk_test_xxx
   ```
5. Create `app.py` yourself. It should:
   - call `load_dotenv()` and read the key with `os.getenv`
   - set `stripe.api_key = ...`
   - create a FastAPI app: `app = FastAPI()`
   - add a `GET /health` route that calls `stripe.Product.list(limit=1)` and returns it (FastAPI converts dicts to JSON automatically)

   Run `uvicorn app:app --reload --port 3000` and open http://localhost:3000/health. Bonus: FastAPI gives you free interactive docs at http://localhost:3000/docs.

**Why this matters:** the secret key lives only on the server. If it ever reaches the browser, anyone can charge or refund on your account.

**Checkpoint:** `/health` returns JSON from Stripe (an empty list is fine). Paste your code or any error here (never paste the real key) and I'll review it, then we do Lesson 2.

## Preview: Lesson 3 shape (don't copy yet, try to write it after Lesson 2)

```python
session = stripe.checkout.Session.create(
    mode="subscription",
    line_items=[{"price": PRICE_ID, "quantity": 1}],
    customer=user.stripe_customer_id,      # or customer_email for first time
    success_url=f"{BASE}/success?session_id={{CHECKOUT_SESSION_ID}}",
    cancel_url=f"{BASE}/pricing",
    client_reference_id=str(user.id),      # lets the webhook find your user
)
return RedirectResponse(session.url, status_code=303)  # from fastapi.responses
```
