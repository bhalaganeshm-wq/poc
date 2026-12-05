# Textiles Billing

GST billing software for textile shops. The backend is **Python (FastAPI)**, the frontend is **React (Vite)**, and the data lives in **PostgreSQL**. You can host all of it for free.

## Features

- **GST tax invoices.** The app works out CGST + SGST or IGST from the shop's state and the buyer's state. It also handles per-line discounts, rounds the total to the nearest rupee, prints the amount in words (Indian numbering) and numbers bills by financial year (`SLT/2026-27/0001`).
- **Products and stock.** Each product has an HSN code, a unit (metre, piece, kg, set, roll, yard) and a GST rate (0/5/12/18/28%). Billing reduces stock and cancelling a bill puts it back. Low stock raises an alert.
- **Customers.** Typing a GSTIN checks its check digit, fills in the state and PAN, and warns if that buyer is already saved. **Fetch details** fills in the registered name and address from GST records. This needs a lookup key: there is a free trial of 20 lookups at [gstincheck.co.in](https://gstincheck.co.in), and after that it is about ₹0.60–0.80 per lookup. Set the key as `GSTIN_API_KEY`. Unregistered buyers are supported.
- **Bill numbering by financial year.** Numbers look like `SLT/2026-27/0001` and restart at 0001 on 1 April automatically. Under **Settings → Invoice numbering**, an admin can set the next number for this year or next year, for example to continue from older software. Numbers can only move forward, never back onto a number already used, as GST requires. Invoices can be filtered by financial year.
- **Payments.** You can take part payments in cash, UPI, card, bank transfer or cheque. Each bill is marked Unpaid, Partial or Paid, and the app tracks what is still owed.
- **Printing.** Bills print from the browser and download as PDFs.
- **Send bills to customers.** Each bill has WhatsApp, SMS and Share PDF buttons that send from your own phone for free. To send SMS straight from the app, connect an Android phone under **Settings → SMS gateway** using [textbee.dev](https://textbee.dev). Its free plan allows 50 SMS a day and 300 a month, and messages go out from your SIM. You can use **Twilio** instead: its free trial only sends to numbers you verify in the Twilio Console, and after you upgrade each SMS is charged.
- **Dashboard.** It shows today's and this month's sales, money still owed, a 14-day sales chart, low-stock items and recent bills.
- **Users and roles.** *Admin* users can do everything. *Staff* can bill, manage customers and products, and take payments. Only admins can cancel bills, delete records, change shop details or manage users.

## Security

| Area | What is done |
|---|---|
| Passwords | Hashed with bcrypt (cost 12), minimum 8 characters |
| Sessions | Signed JWT in an **httpOnly, Secure, SameSite** cookie. JavaScript cannot read it, so a script injected into the page cannot steal it |
| Session revocation | Changing or resetting a password, or disabling a user, signs out every existing session |
| Brute force | 5 failed logins per user and IP lock that pair out for 15 minutes. Logins take the same time whether or not the username exists, so attackers cannot use timing to find valid usernames |
| CSRF | Every change request must carry an `X-Requested-With` header, which a cross-site form can't send |
| Headers | Strict Content-Security-Policy, HSTS, X-Frame-Options DENY, nosniff, Referrer-Policy, Permissions-Policy |
| Input | Pydantic checks every field: GSTIN format, state code, HSN code, GST rate, lengths and number ranges. All queries go through the SQLAlchemy ORM, so SQL injection is not possible. Search wildcards are escaped |
| Authorisation | Every API route requires a signed-in user, and admin-only routes check the role on the server |
| Secrets | The app refuses to start in production without a strong `SECRET_KEY` and an `ADMIN_PASSWORD`. No secrets are in the repo |
| Container | Runs as a non-root user. API docs are turned off in production |
| Supply chain | Exact version pins, Dependabot updates every week, and `npm audit` in CI |

## Free hosting (about 10 minutes)

| Piece | Free service | What you get free |
|---|---|---|
| Database / cloud storage | [Neon](https://neon.tech) Postgres | 0.5 GB that does not expire, with daily backups |
| App hosting (API + website) | [Render](https://render.com) web service | Free HTTPS URL that redeploys on every push |
| Code and CI | GitHub | Tests run on every push |

Invoice PDFs are generated when someone asks for one, so there is nothing to store besides the database.

### Step 1: Create the database (Neon)
1. Sign up at https://neon.tech (you can use GitHub login) and create a project. Pick the **Singapore** region, the closest to India.
2. Copy the **connection string**. It looks like `postgresql://user:pass@ep-xxx.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`.

### Step 2: Deploy the app (Render)
1. Sign up at https://render.com with GitHub.
2. Click **New → Blueprint** and choose this repository. Render reads `render.yaml`.
3. When Render asks, paste the Neon string into `DATABASE_URL` and choose a strong `ADMIN_PASSWORD`. Render generates `SECRET_KEY` for you.
4. Click **Apply**. The first build takes about 5 minutes. Then open `https://textiles-billing-xxxx.onrender.com` and sign in as `admin`.
5. Go to **Settings** and fill in your shop name, GSTIN, state, bank details and invoice prefix.

> Render's free plan sleeps after 15 minutes without visitors, so the first visit after that takes about 30 seconds. Your data is safe in Neon and is not affected.

## Run on your computer

**With Docker (easiest):**
```bash
docker compose up --build
# open http://localhost:8000   user: admin   password: admin12345
```

**Without Docker (for development):**
```bash
# terminal 1: API on :8000 (uses a local SQLite file)
cd backend
python -m venv .venv && .venv\Scripts\activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload

# terminal 2: React on :5173, which forwards /api to :8000
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 and sign in with `admin` / `admin12345`, the development default. While developing, the API docs are at http://localhost:8000/api/docs.

**Tests:**
```bash
cd backend && python -m pytest -q
```

## Project layout

```
backend/
  app/
    main.py          app setup, security middleware, serves the React build
    config.py        settings from environment variables
    database.py      SQLAlchemy engine (Postgres or SQLite)
    models.py        tables: users, company, customers, products, invoices, items, payments
    schemas.py       validated request/response shapes
    security.py      bcrypt, JWT cookie, login throttle, role checks
    billing.py       GST maths, rounding, amount in words, financial year
    pdf.py           PDF tax invoice
    routers/         auth, users, company, customers, products, invoices, dashboard
  tests/             pytest suite
frontend/
  src/
    pages/           Dashboard, New Bill, Invoices, Invoice view, Customers, Products, Settings, Users
    components/      Layout, Picker, forms, shared UI
    api.js           fetch wrapper (cookie session + CSRF header)
    format.js        INR formatting + live GST preview
Dockerfile           builds React, then the Python image that serves both
render.yaml          Render blueprint (free plan)
docker-compose.yml   local Postgres + app
```

## Environment variables

| Name | Required | Description |
|---|---|---|
| `DATABASE_URL` | yes (prod) | Postgres connection string. If it isn't set, the app uses SQLite in `backend/textiles.db` |
| `SECRET_KEY` | yes (prod) | Random string, 32+ characters, used to sign sessions |
| `ADMIN_PASSWORD` | yes (first run) | Password for the first admin account |
| `ADMIN_USERNAME` | no | Defaults to `admin` |
| `APP_ENV` | no | `production` turns on Secure cookies and HSTS, turns off API docs, and requires a strong secret |
| `ACCESS_TOKEN_MINUTES` | no | How long a session lasts. Default 480 (8 hours) |
| `GSTIN_API_KEY` | no | Turns on **Fetch details** for GSTINs (gstincheck.co.in key) |
| `GSTIN_API_URL` | no | Lookup URL template with `{key}` and `{gstin}`. Change it only to use another provider that returns GST-portal style JSON |
| `CORS_ORIGINS` | no | Only needed if you host the frontend on a different domain |
