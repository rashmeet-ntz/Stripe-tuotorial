# Lesson 4: Webhooks

**Goal:** Stripe tells your server what happened, and your app updates the user's subscription state from that.

## Why webhooks

Payments happen outside your app (Stripe's page, renewals at 3am, cards expiring, cancellations in the portal). Only Stripe knows. A webhook is Stripe sending an HTTP POST to your endpoint: "event `customer.subscription.updated` happened, here is the object."

**Rules of webhooks**
1. **Verify the signature.** Anyone can POST to your URL. The `Stripe-Signature` header, checked with your webhook secret, proves it was Stripe.
2. **Use the raw body.** The signature covers the exact bytes. If a framework parses and re-serializes the JSON, verification fails. That is why we use `await request.body()`.
3. **Be idempotent.** Stripe may deliver an event more than once. Handling it twice must not break anything.
4. **Respond 2xx fast.** Non-2xx or a timeout means Stripe retries (up to 3 days in live mode). Do slow work in a background job.
5. **Don't rely on order.** Events can arrive out of order. When unsure, re-fetch the object from Stripe (we do this for `checkout.session.completed`).

## Events we handle

| Event | Meaning | What we do |
|-------|---------|-----------|
| `checkout.session.completed` | User finished the payment page | Fetch the subscription, save it |
| `customer.subscription.created/updated` | Status, plan or renewal changed | Save status and price |
| `customer.subscription.deleted` | Subscription ended | Status becomes `canceled`, access removed |
| `invoice.payment_failed` | Renewal charge failed | Log; status becomes `past_due` |

Subscription `status` values: `trialing`, `active`, `past_due`, `unpaid`, `canceled`, `incomplete`. Grant access for `active` and `trialing`.

## Code walkthrough (already added to `app.py`)

**1. Secret and state**
```python
WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET")
PROCESSED_EVENTS = set()      # idempotency memory; a DB table in Lesson 5
```
`FAKE_USER` gained `subscription_id`, `subscription_status`, `price_id`.

**2. The endpoint**
```python
@app.post("/webhook")
async def stripe_webhook(request: Request):
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")
    event = stripe.Webhook.construct_event(payload, sig_header, WEBHOOK_SECRET)
```
`construct_event` verifies the signature and timestamp (rejecting replays), then parses the JSON. It raises `ValueError` for bad JSON and `SignatureVerificationError` for a bad signature. We turn both into HTTP 400.

It is `async def` because reading the body is async. Calls into the blocking Stripe SDK inside it are OK for a tutorial; in production, move them to a background task.

**3. Idempotency**
```python
if event["id"] in PROCESSED_EVENTS:
    return {"received": True, "duplicate": True}
```
Every event has a unique ID. We record it after handling.

**4. Routing and the sync helper**
`update_user_from_subscription(sub)` copies `id`, `status` and the price ID onto the user. All the subscription-related events funnel into this one function, so your "source of truth" logic lives in one place.

**5. Gating**
`GET /premium` returns 402 unless `subscription_status` is `active` or `trialing`. `GET /me` shows what the app currently believes.

## Step by step: test it

**A. Stripe CLI** (already installed on your machine). Log in once:
```
stripe login
```

**B. Forward events to localhost.** In a second terminal:
```
stripe listen --forward-to localhost:3000/webhook
```
It prints `Ready! Your webhook signing secret is whsec_...`. Copy that value.

**C. Put it in `.env`:**
```
STRIPE_WEBHOOK_SECRET=whsec_...
```
Restart uvicorn (the secret is read at startup). Note: this `whsec_` is for the CLI only. A real deployed endpoint has its own secret from Dashboard -> Developers -> Webhooks.

**D. Run the full flow**
1. Open http://localhost:3000/premium: you get 402.
2. Go to `/pricing` and subscribe with `4242 4242 4242 4242`.
3. Watch the `stripe listen` terminal show events and `[200]` responses.
4. Open `/me`: status should be `active`.
5. Open `/premium`: you get the welcome message.

**E. Cancel and watch it revoke:** Dashboard -> Subscriptions -> your sub -> Cancel. Reload `/me`: status `canceled`; `/premium` is 402 again.

**F. Replay for idempotency:** `stripe events resend evt_xxx` (ID from the listen output). The response says `duplicate: true`.

## Gotchas you will hit

- **`FAKE_USER` resets every time uvicorn reloads** (it is in memory). The new run has `stripe_customer_id = None`, so webhooks for the old customer print "Webhook for unknown customer". Fix: after a reload, subscribe again, or wait for Lesson 5 where it lives in a database.
- **Signature error (400):** wrong `whsec_`, a stale one from a previous `stripe listen`, or the body was modified. Restart both after changing `.env`.
- **Nothing arrives:** `stripe listen` must be running the whole time, forwarding to the right port.
- Use `stripe trigger invoice.payment_failed` to send sample events. Those belong to fake customers, so you will see "unknown customer"; that is expected.

## Checkpoint

- `/premium` is locked before paying, open after, locked again after cancel.
- Commit: `git add . && git commit -m "Lesson 4: webhooks"`

## Quiz yourself

1. Why must we read `request.body()` rather than accept a pydantic model?
2. A customer's card fails on renewal. Which events fire, and what should `/premium` do after the retry window ends?
3. Why re-fetch the subscription on `checkout.session.completed` instead of trusting event order?
