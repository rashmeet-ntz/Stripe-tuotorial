# Lesson 1: Setup and first Stripe call

**Goal:** a FastAPI server that proves it can talk to Stripe.

## Step 1. Environment

```
python -m venv venv
venv\Scripts\activate
pip install fastapi "uvicorn[standard]" stripe python-dotenv
pip freeze > requirements.txt
```

- `venv` isolates this project's packages from the rest of your machine.
- `fastapi` is the web framework, `uvicorn` is the server that runs it.
- `stripe` is the official SDK, `python-dotenv` loads `.env` into environment variables.
- `requirements.txt` lets anyone (including future you) recreate the setup with `pip install -r requirements.txt`.

## Step 2. Secrets in `.env`

```
STRIPE_SECRET_KEY=sk_test_xxx
```

Secrets never go in code or Git. `.gitignore` already blocks `.env`; `.env.example` is the safe template that is committed.

## Step 3. Write `app.py`, one piece at a time

**3a. Imports**

```python
import os
import stripe
from dotenv import load_dotenv
from fastapi import FastAPI
```

**3b. Load the key and configure the SDK**

```python
load_dotenv()                                   # reads .env into os.environ
stripe.api_key = os.getenv("STRIPE_SECRET_KEY") # every stripe.* call now uses this key
```

If `os.getenv` returns `None`, Stripe raises an authentication error. That is your first debugging hint.

**3c. Create the app**

```python
app = FastAPI()
```

**3d. First route**

```python
@app.get("/health")
def health():
    products = stripe.Product.list(limit=1)
    return {"ok": True, "product_count_sample": len(products.data)}
```

- `@app.get("/health")` binds an HTTP GET on that path to the function.
- `stripe.Product.list(limit=1)` makes a real HTTPS call to Stripe. If it succeeds, your key works.
- We return our own small dict instead of the raw Stripe object. Good habit: never leak more than needed.
- The function is a plain `def`, so FastAPI runs it in a thread pool. That is correct here because the Stripe SDK is blocking. (An `async def` would block the event loop on a blocking call.)

## Step 4. Run

```
uvicorn app:app --reload --port 3000
```

`app:app` means "file `app.py`, variable `app`". `--reload` restarts on save.

Open http://localhost:3000/health and http://localhost:3000/docs (auto-generated, interactive).

## Checkpoint

- `/health` returns `{"ok": true, ...}`.
- Commit it: `git add . && git commit -m "Lesson 1: FastAPI + Stripe health check"`

## Common errors

| Error | Cause |
|-------|-------|
| `AuthenticationError: Invalid API Key` | `.env` missing, wrong name, or key has stray spaces/quotes |
| `ModuleNotFoundError` | venv not activated |
| `Error loading ASGI app` | wrong `app:app` or you're in the wrong folder |
