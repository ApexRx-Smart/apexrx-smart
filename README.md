# ApexRx-Smart

ApexRx-Smart is a medicine availability platform designed to help patients, healthcare professionals, pharmacies, and suppliers access information about medicine availability.

The project includes a static frontend, a FastAPI backend, and a PostgreSQL database schema. The backend implements the v6 data model and API for patients, pharmacies, suppliers and administrators. The frontend is connected to it: the homepage medicine search, pharmacy and supplier registration and sign-in, organization profile and document upload, and the pharmacy and supplier dashboards all use the live API.

| Part | Hosted on (test deployment) |
|---|---|
| Frontend | Netlify (static, publish directory `frontend/`) |
| Backend | Render: https://apexrx-smart.onrender.com |
| Database | Neon (PostgreSQL) |

## Project Structure

```text
apexrx-smart/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── scripts/
│   │   └── services/
│   ├── alembic/
│   ├── tests/
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── alembic.ini
├── database/
│   └── db_implementation_script.sql
├── frontend/
│   ├── assets/
│   │   ├── images/
│   │   └── logos/
│   ├── css/
│   ├── js/
│   │   ├── admin.js         # admin dashboard
│   │   ├── config.js        # backend address (API_BASE_URL)
│   │   ├── api.js           # API client used by every page (window.ApexAPI)
│   │   ├── script.js        # homepage, including medicine search
│   │   ├── registration.js  # pharmacy and supplier registration and sign-in
│   │   ├── dashboard.js     # pharmacy and supplier dashboards (with dashboard-data.js, dashboard-i18n.js, dashboard-forecast.js, dashboard-reservations.js)
│   │   ├── reservations.js  # patient reservations page (with reservations-i18n.js)
│   │   ├── pharmacies-i18n.js
│   │   └── pharmacies-motion.js
│   ├── tests/
│   │   ├── e2e_admin.py     # Playwright check of the admin dashboard (local only)
│   │   ├── e2e_reservations.py  # Playwright check of patient reservations (local only)
│   │   └── e2e_pharmacy_reservations.py  # Playwright check of the pharmacy Reservations workspace
│   ├── reservations.html     # patient reservations (sign in, reserve, follow, cancel)
│   ├── ops-console-7f3k9q.html           # admin dashboard (ApexRX staff)
│   ├── index.html
│   ├── pharmacies.html
│   ├── pharmacy-dashboard.html
│   ├── supplier-dashboard.html
│   └── README.md            # how each page and control maps to the API
├── apexrx_customer_bases_roles_and_functions.md   # business rules for the v6 model
├── PHARMACY-WORKFLOW.md
└── README.md
```

## Frontend

The frontend is a static website (HTML, CSS and vanilla JavaScript). No build step is required. It supports English, French and Kinyarwanda.

### Backend address

Every page loads `js/config.js` before `js/api.js`:

```js
window.APEX_CONFIG = {
    API_BASE_URL: "https://apexrx-smart.onrender.com"
};
```

`api.js` uses `window.APEX_CONFIG.API_BASE_URL`, and falls back to `http://127.0.0.1:8000` when it is not set. To work against a local backend, change the URL in `config.js` to `http://127.0.0.1:8000` and don't commit that change.

Whichever backend you use must list the frontend's address in its `CORS_ORIGINS` (see [Configure](#1-configure)).

### Run locally

From the repository root, run:

```bash
python -m http.server 5501 --directory frontend
```

Open the following pages in your browser:

- Home page: http://localhost:5501/
- Pharmacy workflow: http://localhost:5501/pharmacies.html
- Admin dashboard: http://localhost:5501/ops-console-7f3k9q.html

Stop the server with `Ctrl+C`. VS Code Live Server works too, on port 5501.

### What is connected to the API

[frontend/README.md](frontend/README.md) maps every page and control to its endpoint. In short:

- **Homepage search** calls `GET /search/pharmacies`. It shows availability, price, location and how fresh the data is, never exact quantities.
- **Compare pharmacies** (`search.html`, the homepage's **See more**): filter by price range and distance, sort by price or nearest, use your location or a typed place, then open a pharmacy to see it on a map with the route from you and directions in Google Maps or OpenStreetMap. Maps use free OpenStreetMap services (no key, no billing); see `frontend/README.md`.
- **Registration** (`pharmacies.html` and `suppliers.html`, both driven by `js/registration.js`): Account -> Verify email -> Details -> Documents -> Review.
  - **Account:** `POST /auth/register` then sign in (an existing email signs in instead), or "Already have an account? Sign in".
  - **Verify email:** skipped while email delivery is temporarily disabled (see [Email: temporarily disabled](#email-temporarily-disabled)); the details step says so. The verification code is kept for when email returns.
  - **Details:** business name and phone, branch or warehouse name, WhatsApp (optional), a structured Rwandan address (province, district, sector, cell, village from `frontend/data/rwanda-locations.json`, plus street or landmark) and optional coordinates ("Use my current location"). Stored on the organization and its first location.
  - **Documents:** pharmacy license, business license and owner ID for pharmacies; business license and owner ID for suppliers.
  - **Review:** the real status, ApexRX's review note, the stored details and documents, uploads, and "Resubmit for review" after a rejection. Then the dashboard opens.
  - **Resuming:** progress is read back from the backend, so signing in again continues an incomplete registration where it stopped.
  - The page always shows which account is signed in ("Signed in as … · Sign out"). There is no payment or subscription step, and phone numbers are contact details only.
- **The pharmacy and supplier dashboards** (`pharmacy-dashboard.html`, `supplier-dashboard.html`, `js/dashboard.js`) run the business day to day, on real backend data:
  - **Pharmacy:** overview, compare supplier prices and send an order at the listed price, messages with suppliers (stored in ApexRX), procurement requests and quotations, notifications, supplier orders, stock per branch, branches and team.
  - **Supplier:** overview with the order pipeline, requests per pharmacy, orders (offer, accept, decline, prepare, dispatch), catalogue and stock per depot, depots and team.
  - **Team:** invite by email and role (no account needed; see [Staff accounts and invitations](#staff-accounts-and-invitations)), renew or revoke invitations, change roles, deactivate, remove.
  - **Organization selector:** for users who belong to several organizations; it opens the matching dashboard.
  - Buttons follow the user's role, but the backend enforces every rule. See `frontend/README.md`.
- **Joining an existing pharmacy:** someone who registers to work at an existing pharmacy chooses "Joining an existing pharmacy instead?". They wait for the owner or a manager to invite their email, instead of registering a new pharmacy. Staff normally just accept the invitation email and then use *Staff sign-in*.
- **Supplier registration (`suppliers.html`):** the same journey with `type: "supplier"` and a warehouse; same API and admin review as pharmacies.
- **Public pages:**
  - `how-it-works.html`, `about.html` (placeholder content to replace) and `legal.html` (placeholder privacy, terms and cookie pages, not approved policies).
  - They share one header and footer, from `js/site-layout.js`.
  - Both registration pages have an "Already have an account? Sign in" switch, and every password field has a show/hide button.
  - See `frontend/README.md`.
- **Just exploring?** opens the dashboard with sample data and no account (`?preview=1`), labelled as a preview.

- **The admin dashboard** (`ops-console-7f3k9q.html`) lets ApexRX staff review registrations. See [Admin dashboard](#admin-dashboard).

Not connected yet, and shown as such on the dashboards: stock batch numbers and expiry dates (no API), forecasting (example data), and plans and payments. There is no subscription or payment anywhere.

### Verify frontend changes

After making changes, check the following:

1. Open the home page and verify the Kigali map, logos, audience images, and animations.
2. Select English, French, and Kinyarwanda and verify that the language selection is applied.
3. Search for a medicine on the home page and check that results come back from the backend. An empty database returns no results: see [Test data](#test-data).
4. Open the pharmacy workflow and register with a new email and matching passwords (8 characters minimum). With email disabled (the default), registration goes straight to the details; fill them in, upload the documents and check the review. To exercise the dormant email flows locally, run the backend with `APP_ENV=development EMAIL_PROVIDER=mock EMAIL_VERIFICATION_REQUIRED=true` and open links from `GET /dev/email/latest`.
5. On the dashboard, check the profile and document statuses (Branches and team). Sign in as an **approved** pharmacy to try Compare prices, and as an approved supplier to answer its request.
6. Check narrow and wide layouts, navigation, return navigation, and social links.

External Google Fonts and the YouTube background need network access and are subject to browser and provider restrictions.

See [PHARMACY-WORKFLOW.md](PHARMACY-WORKFLOW.md) for more details about the workflow.

## Backend

The backend is a FastAPI + SQLAlchemy 2 + PostgreSQL API, with Alembic migrations. It implements the v6 data model described in `apexrx_customer_bases_roles_and_functions.md`:

- **Patients** search for medicines and pharmacies without an account. They see the availability status (`in_stock` / `low_stock` / `unavailable`), the price, the location and how fresh the information is. They never see exact quantities.
- **Pharmacies** register, get verified, add staff with their own accounts, record stock and selling prices per branch, search supplier stock (exact quantities), and place purchase orders.
- **Suppliers** register, get verified, record warehouse stock and prices, and receive, accept, counter, reject and fulfil orders.
- **Admins** (ApexRx staff) review organizations and their documents, maintain the shared catalogue, and manage accounts.

### Prerequisites

- Python 3.12+ (developed on 3.13)
- PostgreSQL 13+

### 1. Configure

```bash
cd backend
cp .env.example .env    # then edit DATABASE_URL and JWT_SECRET_KEY
```

| Variable | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | yes | `postgresql+psycopg://USER:PASSWORD@HOST:PORT/DB` |
| `JWT_SECRET_KEY` | yes | Token signing secret: **at least 32 random characters**. Placeholder/example values (including the one in `.env.example`) are rejected at startup, and the value is never echoed in errors. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | no | Default 30 |
| `CORS_ORIGINS` | no | Comma-separated. Default: `http://127.0.0.1:5501,http://localhost:5501` |
| `SUPABASE_URL` | production | Supabase project URL, e.g. `https://<project-ref>.supabase.co`. With the key, document files go to Supabase Storage |
| `SUPABASE_SECRET_KEY` | production | Supabase **secret** key (`sb_secret_...`, or the legacy `service_role` key). Backend only: never put it in the frontend |
| `SUPABASE_BUCKET_NAME` | no | Default `organization-documents`. The bucket must be **private** |
| `TRUSTED_CLIENT_IP_HEADER` | no (leave unset) | Header holding the real client IP. **Set it only after `tools/render-ip-check` shows that the proxy overwrites it.** Otherwise clients choose their own value. `X-Forwarded-For` is refused. See [Login rate limiting](#login-rate-limiting) |
| `PHONE_VERIFICATION_REQUIRED` | no | Default `false`. When `true`, new accounts must verify their mobile number by SMS code before using ApexRX. **Only with live SMS**: production refuses to start with it on and a sandbox key. See [Phone verification](#phone-verification-by-sms-code) |
| `SMS_PROVIDER` | for SMS | `esms` (eSMS Africa). `mock` for development/tests only (refused in production). Unset: SMS is unavailable |
| `OTP_HMAC_SECRET` | for SMS | At least 32 random characters, different from `JWT_SECRET_KEY`. Keys the stored HMAC of every code. Backend only |
| `ESMS_MODE` | for SMS | `sandbox` (default; needs an `esms_test_` key, free, nothing reaches a phone) or `live` (needs an `esms_live_` key) |
| `ESMS_API_KEY` | for SMS | eSMS Africa API key (dashboard: Developers → API keys). Backend only |
| `ESMS_SENDER_ID` | no | Approved sender ID (letters, digits, hyphen; up to 11). Unset: the route's default sender |
| `ESMS_BASE_URL` / `ESMS_TIMEOUT_SECONDS` | no | Defaults `https://sms.esmsafrica.io/api` / 10 |
| `ESMS_WEBHOOK_SECRET` | no | eSMS webhook signing secret, for delivery reports at `POST /webhooks/esms/delivery`. Unset: that endpoint answers 404 |
| `SUPPORT_CONTACT_EMAIL` / `SUPPORT_CONTACT_PHONE` | no | How pharmacies and suppliers reach ApexRX about their application, shown on the application status page (`GET /auth/capabilities` → `support_contact`). Unset: the page shows no contact details |
| `OTP_TTL_SECONDS` / `OTP_MAX_ATTEMPTS` / `OTP_RESEND_COOLDOWN_SECONDS` | no | Defaults 300 (5 minutes) / 5 / 60 |
| `OTP_MAX_SENDS_PER_PHONE_PER_HOUR` / `_PER_USER_PER_HOUR` / `_PER_IP_PER_HOUR` | no | Defaults 5 / 5 / 20 (per IP only with a verified `TRUSTED_CLIENT_IP_HEADER`) |
| `OTP_MAX_FAILED_ATTEMPTS_PER_USER_PER_HOUR` / `OTP_MAX_SENDS_GLOBAL_PER_HOUR` | no | Defaults 15 / 300 |
| `DEVICE_TOKEN_MAX_AGE_DAYS` | no | Default 90. Lifetime of the "known browser" tokens |
| `LOGIN_MAX_FAILURES_PER_ACCOUNT` / `LOGIN_MAX_FAILURES_PER_IP` / `LOGIN_FAILURE_WINDOW_SECONDS` | no | Defaults 5 / 20 / 900 (15 minutes) |
| `RATE_LIMIT_STORAGE_URI` | no | Default `memory://` (per process). Use e.g. `redis://host:6379` with several instances |
| `DOCUMENT_STORAGE` | no | `auto` (default: Supabase when the two variables above are set, otherwise local disk), `supabase` or `local` |
| `UPLOAD_DIR` | no | Local document storage only (development). Default `backend/uploads/` |
| `MAX_UPLOAD_SIZE_BYTES` | no | Default 10 MB |
| `DEFAULT_CURRENCY` | no | Default `RWF` |
| `APP_ENV` | no | `production` (default), `development` or `test`. Only non-production allows the mock email provider and the `/dev` endpoints. On Render, any value other than `production` stops the service from starting |
| `EMAIL_VERIFICATION_REQUIRED` | no | Default `false` while email is disabled. Do not set it to `true` without an email provider: new organizations could not register |
| `EMAIL_PROVIDER` | no | Leave unset in deployments (email is disabled). `mock` exists for development and tests only and is refused in production |
| `SESSION_IDLE_TIMEOUT_MINUTES` / `SESSION_MAX_AGE_HOURS` | no | Defaults 30 / 12. See [Sessions](#sessions) |
| `INVITATION_TTL_HOURS` | no | Default 72. Staff invitation links |
| `PASSWORD_RESET_TTL_MINUTES` / `PASSWORD_RESET_MAX_PER_USER_PER_HOUR` / `..._PER_IP_PER_HOUR` | no | Defaults 60 / 3 / 10 |
| `FRONTEND_BASE_URL` | no | Only used for links inside emails (development/tests while email is disabled). Not needed in deployments |
| `EMAIL_VERIFICATION_TTL_MINUTES` / `EMAIL_VERIFICATION_RESEND_COOLDOWN_SECONDS` | no | Defaults 1440 (24 hours) / 60 |
| `EMAIL_VERIFICATION_MAX_SENDS_PER_USER_PER_HOUR` / `..._PER_IP_PER_HOUR` | no | Defaults 5 / 20. The IP limit applies only when the client IP is trustworthy |
| `PHONE_DEFAULT_REGION` / `PHONE_ALLOWED_REGIONS` | no | Defaults `RW` / `RW`. Business phone numbers are normalized with these (contact only, not verification) |

**Security:** never commit `.env`, database credentials, JWT secrets or the Supabase secret key.

### 2. Install

```bash
python -m venv .venv
source .venv/Scripts/activate      # Git Bash on Windows; use .venv/bin/activate on Linux/macOS
python -m pip install -r requirements-dev.txt   # or requirements.txt for production
```

### 3. Create the schema

```bash
alembic upgrade head
```

This works on an **empty database** and on a database still on the **old (batch-based) schema**:

- On an old-schema database, migration `a6f0c2d9e1b4` keeps the `app_user`, `drug` and `product` rows (ids preserved) and **drops the old organization, membership, location, batch and stock rows**, which do not fit the v6 model. Back up first if those rows matter. Carried-over users without a password must have one set again (use `create_admin` or re-register).
- `alembic downgrade 211f0e646448` restores the old schema (keeping users, drugs and products).

`database/db_implementation_script.sql` is the v6 schema (migration `a6f0c2d9e1b4`) as a standalone script, kept for review. It does not contain the later migrations (sessions, email verification, messaging, procurement, notifications, patient reservations), so build real databases with `alembic upgrade head`. If you do build a scratch database from the script, run `alembic stamp a6f0c2d9e1b4` and then `alembic upgrade head`.

### 4. Create an admin and (optionally) demo data

```bash
python -m app.scripts.create_admin --email you@example.com --name "Your Name"
python -m app.scripts.seed_demo     # local development only
```

`create_admin` writes to the database in `DATABASE_URL` (environment first, otherwise `backend/.env`). Everything below is checked **before** anything is written:

- **Target:** it prints the target host and database name, never the credentials.
- **Non-local databases:** for a non-local or production-like database, you must **retype the exact host**, even with `--yes`.
- **New email:** a new platform admin is created. The password is prompted for twice, hidden (or read from `APEXRX_ADMIN_PASSWORD`). Then you type `yes` to confirm (`--yes` skips this prompt only).
- **Email that already has an account:** it shows the account (ID, name, active, admin, organizations) and changes nothing unless you pass the matching flag:
  - `--promote-existing` grants admin to that existing account.
  - `--reactivate` reactivates it if it was deactivated.
  - Passing either flag for an email with no account is refused, since that is usually a typo.
  - An existing account's password is never changed.

`seed_demo` only runs against a **local** database (a loopback host whose name does not look like production: not `neondb`, nothing containing `prod` or `live`). Any other target is refused before anything is written, unless you pass `--allow-remote-database` **and** retype the host. It creates a platform admin with a public password, so never use that flag on production.

`seed_demo` creates an approved pharmacy with two Kigali branches, an approved supplier, five catalogue products, and stock and prices. Its accounts all use the password `demo-password`:

| Email | Role |
|---|---|
| `admin@apexrx.example.com` | Platform admin |
| `pharmacist@apexrx.example.com` | Owner of Kigali Central Pharmacy |
| `supplier@apexrx.example.com` | Owner of Rwanda Medical Supplies |

### 5. Run

```bash
uvicorn app.main:app --reload --port 8000
```

- Interactive docs: http://127.0.0.1:8000/docs (use **Authorize** to paste a token from `POST /auth/login`)
- Health check: http://127.0.0.1:8000/health

### 6. Test

The tests are integration tests against a real PostgreSQL database, because the schema's triggers are part of the behaviour. Point `TEST_DATABASE_URL` at a **disposable** database whose name ends in `_test`. The suite drops and rebuilds its schema.

```bash
export TEST_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/apexrx_v6_test
python -m pytest
ruff check app tests alembic
```

The reservation tests (`tests/test_reservation*.py`) also need a **superuser** test role on that local server: they move deadlines into the past with `session_replication_role = replica`, switch a trigger off and on to build an impossible state, and create a temporary restricted role to prove the application role cannot switch the safeguards off.

The document tests use an in-memory fake of the Supabase Storage client, and the suite forces `DOCUMENT_STORAGE=local`, so tests never touch a real bucket. `tests/test_supabase_live.py` is an optional round trip against the real bucket (a dummy PDF under a random `test-.../` prefix, deleted afterwards). It runs only with `SUPABASE_LIVE_TESTS=1` and the `SUPABASE_*` variables set.

## Email: temporarily disabled

ApexRX has **no email provider** at the moment: the Gmail API integration (and the optional Resend and Brevo adapters) were removed so the service can be deployed without one. The application runs without any email configuration. What that means:

| Feature | While email is disabled |
|---|---|
| Email verification | Not required (`EMAIL_VERIFICATION_REQUIRED` defaults to `false`). Registration goes from the account to the details, and the page says why. `POST /auth/email/send` answers **503**. ApexRX approval of every pharmacy and supplier (documents, review) is unchanged |
| Forgot password / reset | Unavailable. `POST /auth/password/forgot` answers **503** (`reason: email_unavailable`) for every address, before looking the address up, so it reveals nothing. `reset-password.html` says so. A user who forgets their password must contact ApexRX support (no in-app recovery exists yet) |
| Staff invitations | Still available. Nothing is emailed: the owner or manager who creates (or renews) an invitation gets its link once, on screen, with **Copy link**, and gives it to the employee themselves. The list shows "Link given by you (no email)"; **New link** replaces it. Accepting such a link does **not** mark the employee's email as verified |
| Password-changed notice | Not sent (a notification only; the password change itself works) |
| `GET /auth/capabilities` | Public: `{email_delivery, email_verification_required, password_reset, invitation_emails}`, all `false` |

Nothing reports an email as sent unless a provider accepted it. Sessions, sign-out, inactivity, roles, memberships, approval and password hashing do not depend on email.

**Re-enabling email later:** add an adapter implementing `EmailProvider` in `backend/app/services/email/`, register it in `PROVIDERS`, set `EMAIL_PROVIDER` (and `FRONTEND_BASE_URL`, used in the email links) on the server, send a real test message, then set `EMAIL_VERIFICATION_REQUIRED=true` if wanted. The verification, reset and invitation-email code below is kept and tested with the in-memory mock.

### Email verification (dormant)

**Flow (when email is enabled):** a pharmacy or supplier owner creates an account and signs in, ApexRX emails a link to that address, and opening the link verifies it. With `EMAIL_VERIFICATION_REQUIRED=true`, only then can the organization be registered.

| Endpoint | What it does |
|---|---|
| `GET /auth/email/status` (signed in) | `{email, verified, verified_at, required, delivery_available, pending, expires_at, resend_after}`. The registration page uses it to show (or skip) the step and to resume |
| `POST /auth/email/send` `{next}` (signed in) | Applies the limits, stores a hashed token and emails a link to the **account's** address. **503** while email is disabled |
| `POST /auth/email/verify` `{token}` (no session) | Opened from the link by `verify-email.html`. Single use. Errors are 400 with a `reason`: `invalid`, `expired`, `used` or `superseded` |
| `POST /organizations` | With verification required: **403** (`reason: email_unverified`) until the caller's email is verified |

**Links and tokens:**
- `<FRONTEND_BASE_URL>/verify-email.html?next=pharmacy#token=...`. The token (32 random bytes) is in the URL **fragment**, so it is never sent to a server in a request line or Referer. The page removes it from the address bar before calling the API, and the page sets `referrer: no-referrer`.
- Only a SHA-256 hash of the token is stored (`email_verification`), bound to the user and to the address it was sent to. If the account's address changes, or the account is deactivated, the link stops working.
- Valid for 24 hours (configurable), single-use. Sending a new email invalidates the earlier links; a partial unique index lets the database itself refuse a second usable link for the same user.
- Opening the link needs no session, because opening it proves access to the mailbox, which is what is being verified. It can be opened on another device. In the same browser, the registration tab is notified (BroadcastChannel) and also re-checks when it regains focus, so it continues by itself.

**Limits** (as for the former SMS codes, in PostgreSQL so they hold across restarts and instances): a 60-second resend cooldown, at most 5 emails per user per hour and 20 per trustworthy client IP per hour. The user's row and an advisory lock for the IP are locked while checking and recording, so the check is atomic. The limits fail closed: if the database cannot check them, no email is sent (generic 503). The link is stored before the email is sent; a provider failure answers 502, marks the row failed and lets the user retry immediately. Tokens and full addresses never appear in responses or logs (logs show `a***a@example.com`).

**Modes:**
- **Deployment** (`APP_ENV=production`): no provider; the features above are unavailable as described. The mock is refused.
- **Development and tests:** `APP_ENV=development` (or `test`) with `EMAIL_PROVIDER=mock` keeps messages in memory; `GET /dev/email/latest` (signed in) and `GET /dev/email/latest-to?to=` return the latest message with its link. The `/dev` routes are not mounted in production.

**Phone numbers** are business contact details (and later Mobile Money). They are normalized to E.164 with [`phonenumbers`](https://pypi.org/project/phonenumbers/) (`0788 123 456` -> `+250788123456`, numbers from `PHONE_ALLOWED_REGIONS` only), and are never used to verify anyone. The former SMS verification was removed; its old table `phone_verification` and the columns `app_user.verified_phone` / `phone_verified_at` are left in the database untouched (nothing writes them any more) and can be dropped by a later migration.

**Testing locally:**
```bash
cd backend
python -m pytest tests/test_without_email.py tests/test_email_verification.py tests/test_registration_profile.py \
    tests/test_sessions.py tests/test_invitations.py tests/test_password_reset.py
# Browser tests (local backends on the same throwaway database, APP_ENV=development):
#   port 8000: EMAIL_PROVIDER=mock EMAIL_VERIFICATION_REQUIRED=true   (dormant email flows)
#   port 8001: no email, SESSION_IDLE_TIMEOUT_MINUTES=1                (e2e_accounts inactivity part)
#   port 8002: no email, defaults                                      (the deployed configuration)
python ../frontend/tests/e2e_no_email.py
python ../frontend/tests/e2e_registration.py
python ../frontend/tests/e2e_accounts.py
```

## Phone verification by SMS code

ApexRX generates, stores, limits and checks every code; **eSMS Africa only delivers the SMS**. eSMS Africa's own OTP product is not used. Code: `app/services/otp.py` (lifecycle), `app/services/sms/` (delivery: `esms.py`, and `mock.py` for development), `app/api/phone_verification.py` (endpoints), `frontend/verify-phone.html`.

**Flow.** Sign-up (patients, pharmacy and supplier owners) asks for a mobile number, stored as E.164 (`+250…`). When verification is required, the new account is created **locked** (`app_user.phone_verification_required`): the backend refuses every endpoint (403 `phone_verification_required`) except its own details, phone verification, password change and sign-out. The page opens `verify-phone.html`, which sends a code (`POST /auth/phone/send`) and checks it (`POST /auth/phone/verify {challenge_id, code}`). Only then does the account work. The number is always the account's own; it is changed with `PATCH /auth/me`, which never verifies anything.

**Codes.**
- Six digits from `secrets`, valid 5 minutes, at most 5 wrong tries, single use. A new code supersedes the earlier one (database-enforced: one usable code per account).
- Stored only as an HMAC-SHA256 keyed with `OTP_HMAC_SECRET` over the challenge id, account, number and code. The code and the HMAC never appear in responses or logs. Codes are compared in constant time.
- A code verifies only the number it was sent to, and only while that is still the account's number.

**Limits** (PostgreSQL-backed, so they survive restarts and hold across instances; rolling one-hour windows, so nobody can permanently block someone else's number):
- 60 s between codes for the same account and number;
- 5 codes per number per hour (across accounts; the answer is the same whatever account holds the number), 5 per account, 20 per client IP (only with a verified `TRUSTED_CLIENT_IP_HEADER`), 300 per hour on the whole platform (cost and SMS pumping);
- 15 wrong codes per account per hour across all its codes (brute force over several codes).

**Failures.** The code is saved before it is sent; a database error before sending sends nothing (503). If the provider fails, the code is marked undeliverable and the user can retry at once; a number the provider refuses gets a 422 so the user can correct it. A database error while verifying verifies nothing. Nothing is ever marked verified without a correct code.

**Who must verify.**
| Account | Policy |
|---|---|
| Created by sign-up while `PHONE_VERIFICATION_REQUIRED=true` | Locked until verified |
| Created by accepting a staff invitation while required | Locked at first sign-in until they add and verify a number |
| Existing before (or created while not required) | **Never locked.** Prompted ("Verify your mobile number" in the account menu, when SMS works). Must verify if they **change** their number while required |
| Platform admins made with `create_admin` | **Exempt** (an SMS outage can never lock the admin console). The one deliberate exception |

`PHONE_VERIFICATION_REQUIRED=false` (the default) is also the emergency switch: it unlocks everyone at once; nothing is marked verified.

**eSMS Africa.** `POST https://sms.esmsafrica.io/api/messages/send` with `Authorization: Bearer <key>`, an `Idempotency-Key` (the challenge id, so a retry never sends twice) and `{to, text, sender_id?}`. 429 and 5xx are retried once; other errors are not. Delivery reports (`POST /webhooks/esms/delivery`) are accepted only with a valid `X-Webhook-Signature` and only record a status.

**Sandbox, then live.**
1. In the eSMS Africa dashboard create a **test** key (`esms_test_…`). On Render set `SMS_PROVIDER=esms`, `ESMS_MODE=sandbox`, `ESMS_API_KEY=<test key>`, `OTP_HMAC_SECRET=<random>`, and leave `PHONE_VERIFICATION_REQUIRED` unset. Sandbox sends are free and simulated: **no SMS reaches a phone**, so nobody can be required to verify with it.
2. For live SMS: top up the wallet, request a sender ID for Rwanda if eSMS requires one, create a **live** key, then set `ESMS_MODE=live`, `ESMS_API_KEY=<live key>` (and `ESMS_SENDER_ID`). Test with your own number, then set `PHONE_VERIFICATION_REQUIRED=true`. No code changes.

**Testing with the sandbox.** One key variable everywhere: `ESMS_API_KEY`.
- While `PHONE_VERIFICATION_REQUIRED` is off (the default), sign-up, pharmacy and supplier registration and the whole app work without any SMS. Nobody is locked, and unverified accounts are not prompted while the provider is in sandbox mode (sandbox SMS reach no phone). `verify-phone.html` still opens, says "Test mode", and sends simulated codes.
- To complete a code end to end locally, use `SMS_PROVIDER=mock` (development only): the code is read from `GET /dev/sms/latest`, as `frontend/tests/e2e_phone_verification.py` does.

**Checking your eSMS test key against the real sandbox** (no database needed; works in Git Bash on Windows):
1. Add to `backend/.env` (git-ignored; never paste the key in chat or commit it):
   ```
   ESMS_MODE=sandbox
   ESMS_API_KEY=esms_test_...
   ```
2. Run:
   ```bash
   cd backend
   ../.venv/Scripts/python -m app.scripts.check_sms      # Git Bash on Windows
   # macOS/Linux: ../.venv/bin/python -m app.scripts.check_sms
   ```
It sends two simulated messages to eSMS sandbox numbers (no code in them) and checks that a made-up key is refused. It refuses to run with `ESMS_MODE=live` or an `esms_live_` key, so it can never send a paid SMS, and it never prints the key. The test suite ignores these `.env` values: `tests/conftest.py` always uses the mock provider.

Automated tests: `pytest tests/test_phone_verification.py tests/test_sms_esms.py tests/test_check_sms.py` (mock provider and mocked HTTP; no network); `frontend/tests/e2e_phone_verification.py` (browser, mock provider).

## Account types

Every account is a **patient**, **pharmacy** or **supplier** account (`app_user.account_type`, migration `b8d2f6a3c1e7`). The type is fixed when the account is created: by the registration page it was made on (`POST /auth/register` requires `account_type`), or by the invitation that created it (the inviting organization's type).

- **Sign-in is per type.** `POST /auth/login` requires the sign-in page's `account_type` (`patient`, `pharmacy`, `supplier`, or `admin` for the operations console, platform administrators only). The password is checked first, with the usual generic 401. Then, if the account is of another type, the answer is **403 `wrong_account_type`**, which names only the page ("This sign-in is for pharmacies…"). This happens before any session or token exists, so a refused account is never signed in, not even briefly.
- **Joining a business:** only an account of the organization's type can create it (`POST /organizations`), be added to it (`POST /organizations/{id}/members`, 409 otherwise) or accept its invitation with an existing account (403). A patient account never becomes pharmacy or supplier staff; that person is invited with another email address.
- **Every request is checked too.** A membership counts only for an account of the organization's type (`get_org_access`), and patient reservations (`/reservations`) are for patient accounts only (`PatientUser`, 403 otherwise). So a session obtained on one page opens nothing from another group.
- **In the browser:** each page sends its own type. A signed-in customer who opens another group's sign-in page is offered their own workspace or signing out, never a registration. The ApexRX logo leads signed-in customers to their workspace (`reservations.html`, `pharmacy-dashboard.html` or `supplier-dashboard.html`), and the public landing page sends them there. Signed-out visitors, or visitors whose session expired, keep the public site (`js/api.js`).
- **Existing accounts (migration):** each account takes the type of its first membership's organization; an account with no membership becomes a patient. The migration prints how many accounts belong to both a pharmacy and a supplier (they keep the first), and how many patient accounts have no membership and no reservation. The second group includes anyone who started a business registration without creating the organization: they cannot continue it on the business pages until an administrator corrects the type in the database.

## Pharmacy and supplier applications

A business registration moves through: **registration started → documents uploaded → submitted for review → approved, rejected or suspended**. The existing `organization.status` keeps its meaning; `organization.submitted_at` (migration `c9e4a7b2d6f1`) marks the submission (`app/services/applications.py`).

- **Required documents:** pharmacy: pharmacy licence, business licence, owner ID; supplier: business licence, owner ID (the documents the registration has always asked for). Uploads must be one of these types (422 `invalid_document_type`), and pass the existing checks (PDF/PNG/JPG, content matches the type, size limit, private storage).
- **`GET /organizations/{id}/application`** (members, admins): stage (`in_progress`, `awaiting_review`, `approved`, `rejected`, `suspended`), review notes, and each required document's status and rejection reason.
- **`POST /organizations/{id}/submit`** (owners, managers): refused with 409 `documents_missing` until every required document is uploaded and not rejected. It also resubmits a rejected application (`/resubmit` follows the same rules).
- **Approval:** an administrator can approve a pending or rejected application only once it is submitted and every required document is approved (409 `not_submitted` / `documents_not_approved`). Reinstating a suspended organization reviews nothing new. The admin overview counts pending applications that are `awaiting_review` separately from those still `in_progress`, and `GET /admin/organizations?stage=…` filters them.
- **Pending, rejected and suspended businesses** can use only their registration: profile, branches, documents, team, and the application status. Every operational API (stock and offers, conversations and messages, procurement, purchase orders, organization notifications, pharmacy reservations, dashboard insights) answers **403 `organization_not_approved`**, reads included. A resource reached by its own id (an order, a conversation) is 404 to them. This is enforced in `get_org_access(require_approved=True)` and in the membership checks of `app/services/messaging.py` and `orders.py`, not by hiding links.
- **In the browser:** the registration's documents step submits only when every document is chosen. Afterwards, signing in, the dashboards and the logo lead a business that is not approved to **`business-status.html`**. That page shows the stage, what happens next, ApexRX's notes, each document's status and reason, and the support contact (`SUPPORT_CONTACT_*`), with "Continue registration" or "Correct and resubmit" where they apply.
- **Existing organizations (migration):**
  - Approved, rejected and suspended organizations count as submitted, and nothing changes for them.
  - Pending organizations with every required document (none rejected) are submitted, and stay in the review queue.
  - Pending organizations missing a document go back to "in progress": they upload what is missing and submit.
  - The migration prints how many organizations are in each group.

## Branch and depot map locations

Pharmacies and suppliers place their main branch (during registration) and every other branch or depot (dashboard → Settings → Add / Edit) on a map. There are no latitude or longitude fields to type. The picker is `frontend/js/location-picker.js`, and one component serves both places:

- **Use my current location:** the browser Geolocation API, asked for only when this button is pressed. If permission is refused, the location can't be read, or the device is outside Rwanda, the page says so and the map stays usable.
- **Search an address or place:** OpenStreetMap Nominatim, limited to Rwanda, only when "Search" is pressed, at most one request per second. A chosen result fills an empty "street or landmark" field.
- **Click or tap the map**, and **drag the pin** to adjust it. Nobody needs to be at the branch to place it.
- **Map:** the Leaflet copy in `frontend/vendor/leaflet` with OpenStreetMap tiles. These are free and keyless, the same services patient search uses; no paid service is involved. If the map can't load, search and "Use my current location" still work.
- **The server checks the coordinates itself** (`app/schemas/organizations.py`). Both coordinates or neither, and only inside Rwanda (latitude −2.9 to −1.0, longitude 28.8 to 31.0); otherwise 422. They are saved on the branch of the organization the user belongs to; another organization's branch is 404.
- **A map location is required for every branch and depot** (registration and the dashboard refuse to save without one; the server answers 422 to a new branch without coordinates and never lets a location be removed, only moved). Branches saved before this rule keep working and appear in search without a distance; the dashboard marks them "No map location" until their owner places them.

## Branch-scoped pharmacy messaging

A pharmacy-to-supplier conversation belongs to one **pharmacy branch** and one supplier, like a shared chat for that branch (`conversation.pharmacy_location_id`, migration `d5f1b8c3a7e2`). There is one conversation per branch and supplier, and a procurement request goes into its branch's conversation.

| Who | Sees |
|---|---|
| Pharmacy owner | every branch's conversations |
| Pharmacy manager / staff | the conversations of the branches they are assigned to (`membership_branch`), none when unassigned |
| Supplier owner / staff | every conversation of their supplier (one per pharmacy branch) |
| Anyone else | nothing (404), whatever ids they try |

- **Enforced in the backend** (`app/services/messaging.py`):
  - listing (`GET /conversations?organization_id=…&location_id=…`), opening, reading and writing;
  - starting a conversation (`pharmacy_location_id`, required when the pharmacy has several branches);
  - procurement requests;
  - organization notifications about conversations.
- **Branch assignment:** owners assign their managers and staff to branches with `PUT /organizations/{id}/members/{membership_id}/branches {location_ids}`, or Settings → Team → Branches. Members of a pharmacy with a single active branch are assigned to it automatically when they join.
- **Accountability:** every message keeps its sender, the sender's organization (`sender_organization_name`) and, through its conversation, the pharmacy branch (`pharmacy_location`), with its time.
- **In the dashboard:**
  - A pharmacy sees the conversations of the branch selected at the top, and an owner switches branch to see another's.
  - A member not assigned to that branch is told so.
  - A supplier sees one thread per pharmacy branch ("Pharmacy · Branch") and chooses the branch when starting one.
- **Existing records (migration):**
  - Each conversation takes the branch of its procurement requests, or else the pharmacy's main branch (first active).
  - Managers and staff of a single-branch pharmacy are assigned to it. In a multi-branch pharmacy they see no conversation until an owner assigns their branches; the migration prints how many are waiting.
  - No message is changed or deleted.

## Sessions

Every sign-in creates a server-side session (`auth_session`), and every access token names it (`sid`). The backend accepts a token only while its session is usable, so a frontend timer is never the only protection:

| Limit | Default | What happens |
|---|---|---|
| Access token | 30 min (`ACCESS_TOKEN_EXPIRE_MINUTES`) | Short-lived. While the user is active, the page gets a fresh one from `POST /auth/session/activity` |
| Inactivity | 30 min (`SESSION_IDLE_TIMEOUT_MINUTES`) | No user activity for that long: the session ends on the server (`401`, reason `session_idle`) |
| Maximum age | 12 h (`SESSION_MAX_AGE_HOURS`) | Sign in again after that, however active (`session_expired`) |

- **What counts as activity:** only real user input (pointer, keyboard, wheel, touch) and opening or reloading a page. `js/api.js` reports it at most once a minute; ordinary API calls (refreshes, searches as you type, `GET /auth/me`, `GET /auth/session`) never move the inactivity clock, so background requests cannot keep a session alive.
- **Warning:** two minutes before the limit, a banner ("You will be signed out soon because of inactivity" with a countdown) offers **Stay signed in**. At the limit the page signs out (server and browser) and shows "You were signed out after 30 minutes of inactivity".
- **Sign-out** (`POST /auth/logout`, the dashboard's **Sign out**, the public header's **Sign out**, the registration page's "Sign out"): ends this session only. The token stops working at once. Other people, the same person's other sign-ins, memberships, roles and the organization are untouched.
- **Several tabs:** tabs that share a session (opened from one another) stay in step through a BroadcastChannel: activity in one keeps all alive, a renewed token is shared, and signing out or timing out in one signs out all of them ("You signed out in another tab"). A tab only adopts a token for the session it already has, so nothing can sign a tab in again after a sign-out. A tab opened separately is its own session.
- **No cached private data:** signed-in API responses are sent with `Cache-Control: no-store`, the token lives in `sessionStorage` (cleared when the tab closes), and a page restored by the browser's Back button after a sign-out reloads instead of showing the dashboard again.
- **Password changes:** changing the password signs out every other session; a password reset signs out all of them. Deactivated accounts are refused on every request.
- Tokens issued before migration `f3a9c1d7b2e5` have no session, so everyone signs in once more after the deployment.

## Staff accounts and invitations

ApexRX keeps one account per person: **user → membership (role) → organization**. A pharmacy is an organization, never a shared login.

- **Pharmacy sign-in:** pharmacies have two dedicated pages: `pharmacies.html` registers a pharmacy, `pharmacy-sign-in.html` signs owners, managers and staff in (old links to `pharmacies.html#signin`, `#staff` and `#review` open the sign-in page). Each links only to the other and to password recovery, never to the supplier or patient sign-in. Staff sign in with their own email and password; the backend returns their memberships (`GET /auth/me`) and the dashboard opens on one of them. Someone in several pharmacies chooses one first, and can switch later from the dashboard's organization selector. Every request is authorized on the backend from the membership (`get_org_access`), so changing an organization id in the browser opens nothing.
- **Inviting** (owners and managers, Branches and team → *Invite a team member*): email + role. Managers may invite staff only; owners any role (same rules as before). The employee does **not** need an ApexRX account. `POST /organizations/{id}/invitations` stores the invitation; no membership exists until it is accepted. **While email is disabled** the response carries the link's token once (`share_token`, never stored) and the dashboard shows the link with **Copy link** for the inviter to give to the employee; with email enabled it is emailed instead. Owners and managers see every invitation with its status (pending, accepted with a new or existing account, expired, revoked) and how its link was delivered, and can renew it (**New link** / **Resend**: the old link stops working) or **Revoke** it.
- **Accepting** (`accept-invitation.html`): a new person sets up their own name and password (the owner never sees or chooses it), which creates the account, joins and signs them in. Only an *emailed* link marks the email verified; a link given by the inviter does not. An existing account signs in instead (no second account) and joins; its other memberships and roles are kept. An account with a different email address is refused (`email_mismatch`).
- **Invitation links:** 32 random bytes in the URL fragment; only a SHA-256 hash is stored; bound to the organization and the invited address; single use; expire after `INVITATION_TTL_HOURS` (72); revoked, expired, replaced and used links are refused by the backend with a clear reason. At most one open invitation per organization and address (database-enforced); at most 30 invitations per organization per hour.
- Direct adding of an existing account (`POST /organizations/{id}/members`) still exists in the API; the dashboards use invitations.

## Password reset

**Unavailable while email is disabled.** "Forgot password?" (staff, supplier, admin and invitation sign-ins) leads to `reset-password.html`, which says the feature is temporarily unavailable and to contact ApexRX support; `POST /auth/password/forgot` answers 503 for every address. Signed-in users can still change their password (`POST /auth/me/password`, which signs out their other sessions). There is no admin tool to reset another user's password yet.

When email is re-enabled, the dormant flow works as follows: the same public answer for every address (the email is sent after the response), a single-use link valid 60 minutes stored only as a hash, limits per address (3/hour) and per IP (10/hour), and a successful reset signs out every session and sends a confirmation. Memberships and roles are never touched.

## Password hashing

Passwords are hashed with Argon2id through pwdlib's recommended configuration, `PasswordHash.recommended()` (argon2-cffi defaults: 64 MiB of memory, 3 passes, 4 lanes; `backend/app/core/security.py`). In November 2026 cheaper parameters (19 MiB, 2 passes, 1 lane) were briefly used; that change was reverted. Any hash made with other parameters still verifies and is re-hashed with the recommended ones the next time that user signs in successfully, so no migration is needed.

## Responsiveness

- **Activity indicator:** `js/api.js` shows a thin progress bar at the top of the page while any request is in flight. After 4 seconds it adds a note that the server may be starting up: a free Render instance sleeps when idle, and its first request can take 30 seconds or more.
- **Warm-up:** each page that loads `js/api.js` sends `GET /health` straight away, without waiting for it. A sleeping server and database start waking while the user reads or types.
- **Timeout:** requests time out after 45 seconds, long enough for that wake-up.
- **Fewer, parallel requests:**
  - The admin overview uses one counts request instead of seven.
  - The dashboards load the organization, branches, stock and orders at the same time.
  - Registration saves the location and uploads documents at the same time.
- **Busy buttons:** admin buttons show "Opening…", "Approving…" and similar while they wait.

## Login rate limiting

Failed sign-ins (`POST /auth/login`) are limited with the [`limits`](https://pypi.org/project/limits/) library, using a moving window. The limits are checked **before** the password is verified. A blocked attempt gets **429** with `Retry-After` and "Too many failed sign-in attempts. Please wait about N minutes and try again". The right password is refused too.

| Limit | Default | Counted for | Cleared by |
|---|---|---|---|
| Per account | 5 failures / 15 min | Browsers that haven't signed in to this account before. Keyed on a hash of the normalized email, **whether or not the account exists**, so no account is revealed | A successful sign-in from such a browser |
| Per known browser | 5 failures / 15 min | A browser that sends a valid device token for this account | A successful sign-in from that browser |
| Per client IP | 20 failures / 15 min | Only when the client IP is trustworthy (see below) | Expiry only |

**Known browsers (protection against lockout):**
- Every successful sign-in returns a signed `device_token`. It is tied to that user ID, expires after 90 days, and its signing key is derived from `JWT_SECRET_KEY`.
- `js/api.js` keeps it in `localStorage` for that email and sends it with the next sign-in.
- Someone who knows a user's email can still lock the account for **new** browsers with 5 wrong passwords. The owner's usual browser keeps working, because its attempts are counted separately.
- A device token is not a credential: the password is always required, and a token for one account is ignored for any other.
- Signing in from a new browser while an attack is under way still has to wait for the window to pass.

**Client IP:**
- `X-Forwarded-For` is never trusted: Render appends to it without clearing it.
- Leave `TRUSTED_CLIENT_IP_HEADER` **unset** unless `tools/render-ip-check` shows that a header (for example `CF-Connecting-IP` or `True-Client-IP`) always carries your real IP and can't be forged. Cloudflare's documentation says `True-Client-IP` is added only when it's enabled, and can otherwise be spoofed.
- Without the header, the TCP peer is used. On Render that's a private proxy address, so the per-IP limit is **skipped** rather than becoming one bucket shared by every user. The per-account and per-browser limits still apply, and a warning is logged at startup.

**Storage:** counters live in process memory (`RATE_LIMIT_STORAGE_URI=memory://`). That fits the single Render instance, and the counters reset on restart or deploy. With several instances, use a shared store such as Redis.

## Document storage

Verification documents are files in a **private Supabase Storage bucket**. Their metadata (type, file name, size, review status and the object key in `organization_document.storage_key`) stays in PostgreSQL on Neon.

- **Object keys** are generated by the backend: `org-<organization_id>/<32 random hex characters>.<pdf|png|jpg>`. The uploaded file name is stored only as metadata, so it cannot cause path traversal or overwrite another file. Uploads never overwrite (`upsert=false`).
- **Validation** happens before anything is stored. Only PDF, PNG and JPEG are accepted (415 otherwise), and the content must match the declared type. Empty files are refused (400), as are files over `MAX_UPLOAD_SIZE_BYTES` (413).
- **Downloads** are streamed through the API after the caller is checked:
  - `GET /admin/documents/{id}/download` needs a platform admin.
  - `GET /organizations/{id}/documents/{doc}/download` needs a member of that organization.
  - Anyone else gets 404, 403 or 401.
  - No Supabase URL, signed or public, is ever sent to the browser, and the secret key never leaves the backend.
- **Failures:** if Supabase is unreachable, uploads and downloads return 503 "Document storage is temporarily unavailable". No metadata row is written for a failed upload. A record whose file is not in the bucket returns 404 "missing from storage", and the record itself is kept.
- **Check the configuration** with `python -m app.scripts.check_storage`. It confirms the bucket is private and round-trips a dummy file. It prints no secrets.
- **Files from the old local storage** keep the same key format. `python -m app.scripts.migrate_documents_to_supabase` lists the files it would copy (a dry run). Add `--apply` to upload them under the same keys. No database change is needed.

## Admin dashboard

`frontend/ops-console-7f3k9q.html` is for ApexRX staff. It is marked `noindex` and is **not linked from any public page** (there is no footer link); staff open the URL directly. The unlinked address only keeps the console out of sight: access is still decided by the backend, which refuses every `/admin` request from anyone who is not a platform admin. It uses only existing endpoints, and has one tab per area. The current tab is kept in the URL (`#users`, `#catalogue` and so on).

- **Sign in:** with the normal ApexRX login. Accounts that aren't platform admins are refused, and their token is cleared. The token is kept in `sessionStorage`, like the rest of the site. An expired or invalid token returns you to the sign-in screen. **Sign out** clears it.
- **Overview:**
  - Seven counts: total, pharmacies, suppliers, pending, approved, rejected and suspended.
  - They come from `GET /admin/organizations/counts`: one request and one grouped query for all seven numbers.
  - Clicking a count filters the list by it.
- **Organizations:** a table of name, type, registration date, status and contact details. It has type and status filters, a name or email search, and pagination.
  - What needs attention: organizations and documents awaiting review.
  - Platform numbers: organizations, user accounts, platform administrators, drugs, active products and retired products.
  - The five most searched medicines, and the five searches with no results, over the last 30 days.
  - Each number is the `total` of an existing list endpoint (`limit=1`). There is no summary endpoint. Each card opens the matching section.
- **Organizations:**
  - Seven counts at the top: total, pharmacies, suppliers, pending, approved, rejected and suspended. Clicking a count filters the list by it.
  - A table of name, type, registration date, status and contact details, with type and status filters, a name or email search, and pagination.
- **Organization detail:**
  - **Information:** profile, contacts, review history, locations, members and verification documents.
  - **Documents:** download any document, then approve it or reject it with a reason.
  - **Organization:** approve, reject with notes, or suspend with notes. Only the actions the backend allows from the current status are shown. **Approve** stays disabled while any document is pending.
  - **Stock and purchase orders (read only):**
    - The organization's stock, prices and listing per branch, with each item's change history.
    - Its 20 most recent purchase orders.
    - Admins may read these but not change them. They cannot open a single order: the backend gives order details only to the organizations involved.

- **Documents:** the review queue across all organizations (`GET /admin/documents`).
  - Filter by status: awaiting review, approved or rejected.
  - From each row: download the file, approve it, reject it with a reason, or open the organization.
- **Users:** every account, with a name or email search and a filter for platform administrators.
  - Each row shows the phone (with "Verified by SMS" for accounts verified before SMS verification was removed), the registration date, active or inactive, and admin.
  - **Deactivate** / **Reactivate** and **Make admin** / **Remove admin** use `PATCH /admin/users/{id}`, after a confirmation.
  - Your own row has no buttons. The backend refuses deactivating yourself or removing your own admin access anyway.
  - A deactivated account loses access straight away: existing tokens stop working.
- **Catalogue:**
  - **Drugs:** search by name or therapeutic class, add, edit. **View products** lists the drug's products.
  - **Products:** search by product, brand, drug or exact barcode, with an option to include retired products.
  - Add or edit a product, choosing its drug from a searchable list. A field you clear is removed.
  - **Retire** / **Reactivate** use `is_active`, after a confirmation. Retired products are greyed out and labelled.
  - Duplicate names, products and barcodes are refused by the backend (409), and its message is shown on the form. Save buttons are disabled while saving, so a double click can't create a duplicate.
- **Medicines:** whether patients can reserve each catalogue medicine (`GET /catalogue/reservation-settings`).
  - Every medicine starts **not classified**, so it cannot be reserved. The Overview counts these under "Needs attention".
  - **Classify** / **Edit** sets the classification (non-prescription or prescription only), the stock unit (packs with a unit name and pack size, or single units), and optionally the most per reservation (`PATCH /catalogue/products/{id}/reservation-settings`).
  - Marking a medicine non-prescription asks for a confirmation first. Prescription-only medicines can never be reserved.
  - Each row says whether patients can reserve it and, if not, why. Filter by classification or search; retired medicines are optional.
- **Search insights:** anonymous patient searches (`GET /admin/insights/searches`).
  - Choose the period (7, 30, 90 or 365 days) and how many to show, or show only searches that found nothing.
  - **Check catalogue** looks the search up in the products list, to spot catalogue gaps.
  - Only the search text and counts are shown. No patient details are recorded.

Every rule is enforced by the backend:
- `require_platform_admin` on every `/admin` route and every catalogue write;
- `ORG_TRANSITIONS`;
- the pending-documents check;
- the self-protection rule for user changes;
- the catalogue duplicate checks.

The page's buttons are only for usability. All values from the API are inserted as text, never as HTML.

To check the dashboard end to end against a **local** backend and a disposable database:
- `frontend/tests/e2e_admin.py`: organizations, document review, the session;
- `frontend/tests/e2e_admin_console.py`: overview, document queue, users, catalogue, search insights, loading, empty and error states, and access control;
- `frontend/tests/e2e_admin_medicines.py`: the Medicines tab (counts, classifying, the confirmation, validation, filters).

## API Overview

Authenticated endpoints need `Authorization: Bearer <token>`. List endpoints return `{items, total, limit, offset}` and accept `limit` (max 100) and `offset`. Errors return `{"detail": "..."}`.

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `POST /auth/login` (both require `account_type`, see [Account types](#account-types)), `GET/PATCH /auth/me`, `POST /auth/me/password`. A `phone` given at registration or in `PATCH /auth/me` must be a mobile number (Rwanda by default, `PHONE_ALLOWED_REGIONS`); it is stored in E.164 (`+250…`), else 422 `invalid_phone`. It is the default reservation contact number and the number SMS verification will use once a provider is set up |
| Patient search (public) | `GET /search/medicines?q=`, `GET /search/pharmacies?q=\|product_id=\|drug_id=&lat=&lng=&radius_km=&availability=&min_price=&max_price=&sort=distance\|price\|price_desc\|freshness&record=`, `GET /search/pharmacies/{location_id}` |
| Catalogue | `GET /catalogue/drugs`, `GET /catalogue/products` (public); `POST/PATCH` (admin only) |
| Organizations | `POST/GET /organizations`, `GET/PATCH /organizations/{id}`, `POST /organizations/{id}/resubmit` |
| Members | `GET/POST /organizations/{id}/members`, `PATCH/DELETE /organizations/{id}/members/{membership_id}` |
| Locations | `GET/POST /organizations/{id}/locations`, `GET/PATCH .../locations/{location_id}` (deactivate with `is_active: false`) |
| Documents | `GET/POST /organizations/{id}/documents` (multipart: `document_type`, `file`), `GET .../{doc_id}/download`, `DELETE .../{doc_id}` (pending only) |
| Dashboard insights | `GET /organizations/{id}/insights?location_id=`: stock health, order pipeline, open order value, most requested medicines. Owners and managers only (staff 403) |
| Inventory | `GET /organizations/{id}/inventory`; per location: `PUT/GET/DELETE .../locations/{loc}/stock/{product_id}`, `PUT/DELETE .../stock/{product_id}/offer`, `GET .../stock/{product_id}/adjustments`, `POST .../locations/{loc}/stock/confirm` |
| Supplier discovery | `GET /supplier-offers?pharmacy_organization_id=&q=&lat=&lng=&min_quantity=&sort=price\|distance\|quantity\|freshness` |
| Purchase orders | `POST/GET /purchase-orders`, `GET/PATCH/DELETE /purchase-orders/{id}`, items `POST/PATCH/DELETE .../items[/{item_id}]`, `POST .../reprice`, transitions `POST .../submit\|accept\|counter\|reject\|accept-counter\|start-processing\|dispatch\|mark-delivered\|cancel` |
| Messaging | `GET/POST /conversations` (one conversation per pharmacy and supplier pair; POST returns the existing one), `GET /conversations/contacts?q=`, `GET /conversations/{id}`, `GET/POST /conversations/{id}/messages` (`after_id` to poll; 30 messages a minute per user), `POST /conversations/{id}/read`. Members of the two organizations only (others 404) |
| Procurement requests | `POST/GET /procurement-requests`, `GET /procurement-requests/{id}`, supplier `POST .../viewed\|quotation\|decline`, pharmacy `POST .../cancel`, `POST .../quotations/{qid}/request-revision\|accept\|reject`, `POST .../convert` (creates the supplier order once; repeating returns the same order) |
| Notifications | `GET /notifications?organization_id=`, `POST /notifications/read` |
| Admin | `GET /admin/organizations`, `GET /admin/organizations/counts`, `GET /admin/organizations/{id}`, `POST .../review`, `GET /admin/documents`, `GET .../download`, `POST .../review`, `GET/PATCH /admin/users`, `GET /admin/insights/searches` |
| Legacy (deprecated) | `GET /medicines/availability`: no longer used by the frontend. Kept for older clients, without quantities |

Each purchase order includes `allowed_actions`, the actions the current user may take next, so the UI can show only the valid buttons.

### Roles and rules

**Messaging and procurement requests** (migration `b7c3e9d1f4a6`):
- A conversation belongs to a pharmacy and a supplier organization, not to users: every active member of either can read and write in it; nobody else can see it exists (404), platform admins included. Messages are never edited or deleted (database trigger). Both organizations must be approved to send.
- A procurement request asks one supplier for prices on several medicines. Items are catalogue products or medicines described in words (name, strength, dosage form, pack size), so the supplier does not need to list them and the central catalogue is never changed.
- Request statuses: submitted, viewed, quoted, negotiation, accepted, rejected, cancelled, converted. Quotation statuses: draft, submitted, revision_requested, accepted, rejected, superseded. Every change goes through an action route that checks side, role and current status. A sent quotation is never changed (database trigger): a revision is a new numbered quotation and the previous one becomes superseded.
- Pharmacy owners and managers accept, reject, cancel and convert; staff create requests and ask for revisions. Every supplier role can quote and decline (as with counteroffers on orders).
- Converting creates the order through the existing purchase-order workflow (inserted as a draft, then submitted and accepted at the quoted quantities and prices), with `procurement_request_id` and `quotation_id` on the order. Both are unique, and the request row is locked during conversion, so a repeated or concurrent call returns the same order. Order lines for medicines outside the catalogue have no `product_id` and carry `item_description`.
- Delivery is by polling (the open conversation every 5 seconds, lists and notifications every 20); no paid real-time service. Notifications are stored per organization, with read state per user.

| | Owner | Manager | Staff |
|---|---|---|---|
| Manage members | everyone | staff only | — (can leave) |
| Organization profile, locations, documents | ✓ | ✓ | — |
| Update stock quantities | ✓ | ✓ | ✓ |
| Set prices and listings, delete stock | ✓ | ✓ | — |
| View orders, prepare and edit drafts | ✓ | ✓ | ✓ |
| Submit, cancel and accept counteroffers (pharmacy side) | ✓ | ✓ | — |
| Supplier side: accept, counter, reject, dispatch, cancel | ✓ | ✓ | ✓ |

- Only **approved** organizations can write stock and offers, search suppliers, and create or act on orders. Cancelling is always possible.
- An organization cannot be approved while it has pending documents. It must always keep at least one active owner.
- Order line prices are always the supplier's current listed price, taken on the server. If prices change before submission, `submit` returns `409` with `price_changes`; call `reprice`, then submit again.
- A counteroffer can lower quantities and change prices, and must cover every line. The pharmacy accepts it (`accept-counter`) or cancels the order. Partial fulfilment after acceptance is out of MVP scope.
- Suppliers never see draft orders. Only drafts can be deleted; anything submitted is cancelled instead.
- Locations are deactivated, never deleted, so their stock audit trail and orders stay intact.

### How the database enforces attribution

Every authenticated request sets the database transaction actor (`set_config('app.user_id', ...)`) automatically through a SQLAlchemy session hook (`app/core/database.py`). Database triggers then stamp `updated_by`, `created_by`, `status_changed_by` and `responded_by`, and write the `stock_adjustment` and `purchase_order_status_history` audit rows. The application cannot fake or forget these values. Any script that writes stock, offers or orders must call `set_session_actor(session, user_id)` first (see `app/scripts/seed_demo.py`).

## Patient reservations

Migrations `c8e5a1f7d2b9` and `d4a7e2c9b1f8` and `app/services/reservations.py` add patient medicine reservations; `app/api/reservations.py` exposes them, and the patient pages are `frontend/reservations.html` plus the Reserve button on `frontend/search.html` , and pharmacies work in the **Reservations** screen of `frontend/pharmacy-dashboard.html` (see `frontend/README.md`).

- **Lifecycle:** a patient requests one medicine at one branch (`requested`). The pharmacy confirms (`confirmed`, 24 hours to collect), declines, or lets it lapse (24 hours to respond). A confirmed reservation is collected (the full quantity is deducted from stock), cancelled by the patient or an owner/manager, or expires.
- **Stock held from the request (`d4a7e2c9b1f8`):** a reservation allocates its quantity the moment it is requested, atomically (the stock row is locked, so two requests can never share the same units). A pending request holds it, confirmation keeps it, declining / cancelling / expiry release it, collection consumes it. `stock.quantity` stays the recorded count.
- **Figures:** *recorded* (`stock.quantity`), *held* (open requests and confirmed reservations still inside their deadline: `reservation_allocated()`), *unallocated* (recorded − held, never negative), *kept back* (the branch minimum, below) and *reservable* (`max(0, unallocated − minimum)`). Patient availability (`patient_availability`) is recorded minus held.
- **Branch minimum stock:** `location.reservation_min_stock` (default 0), set per branch by owners and managers in the dashboard's *Reservations › Reservation settings* (`PATCH /organizations/{id}/locations/{loc}` with `reservation_min_stock`, 0 to 1,000,000). It is the quantity of each medicine kept for walk-in customers: a new request needs `reservable ≥ quantity`, otherwise 409 `insufficient_stock` with reason `no_reservable_stock` (no figures are given to the patient). It applies to new requests only: changing it never invalidates an existing reservation, and confirming one only needs the recorded stock to cover it after the other holds.
- **Corrections:** a stock edit below what is held is refused (409 `below_reserved`, with `held_quantity`) unless the client sends `allow_below_reserved: true` after the pharmacy confirms the count; then it shows as a shortfall, nothing is cancelled automatically, and no new request or confirmation may deepen it.
- **Collection:** always the full quantity. If the recorded stock is too low it is refused (`stock_record_insufficient`); staff correct the stock, or an owner/manager overrides with a physical count and a reason. `reservation_collection` records who, when, the stock before and after, and the exact `stock_adjustment` rows.
- **Eligibility:** a medicine is reservable automatically when a platform admin classified it as non-prescription with a stock unit (`pack` with a label such as "box" and a pack size, or `unit` with a label such as "tablet"), the product is active, an approved pharmacy lists it at an active branch, and the branch has reservable stock. There is no per-medicine switch and no branch acknowledgement any more (`product.reservation_enabled` and `offer_unit_acknowledgement` are kept for history but nothing reads them). The per-reservation limit is the medicine's `max_reservation_quantity` if set, else `RESERVATION_DEFAULT_MAX_QUANTITY` (default 5). A unit change is refused while reservations are open; reservations quote the `unit_version` they were made with.
- **Enforced by the database:** who may make each transition, deadlines (measured with `clock_timestamp()`), stock on confirmation and collection, eligibility, immutable records and history. Expiry and cancellation on suspension are the only "system" transitions, and the triggers accept them only when the deadline has really passed or the pharmacy is really suspended.
- **Side effects on existing endpoints:** suspending a pharmacy cancels its open reservations and notifies the patients; a branch cannot be closed, a stock record deleted, or a pack product's pack size changed while reservations for it are open.
- **Expiry:** correct without any job (expired by time everywhere). The scheduled job `python -m app.scripts.expire_reservations` records it and sends the notifications; see [Reservation expiry job](#reservation-expiry-job).
- **Lock order** (documented in the service): organization, location, product, patient, reservations, stock. Exclusive locks on parent rows use `FOR NO KEY UPDATE`.
- **Database role:** the guarantees assume the application's database role does not own the tables, is not a superuser, may not set `session_replication_role` and has no `TRUNCATE`; any of those can get around the triggers. `python -m app.scripts.check_db_role` (read-only) checks all of it and that the role has what the API needs. See [OPERATIONS.md](OPERATIONS.md#2-database-roles) before deploying.

### Reservation expiry job

**What it does.** A reservation is treated as expired the moment its deadline passes: every screen, count and action compares the deadline with the current time, so nothing waits for this job. The job **records** the expiry (status `expired`, the reason, a history row) and **sends the notifications**:

| What lapsed | Patient | Pharmacy |
|---|---|---|
| A request nobody answered within 24 hours | `reservation_expired` | `reservation_request_lapsed` ("expired without an answer") |
| A confirmed reservation not collected within 24 hours | `reservation_expired` | `reservation_expired` ("not collected before its deadline; the stock it held is free again") |

Until it runs, the patient and the pharmacy see the reservation as expired but get no notification.

**How.** `python -m app.scripts.expire_reservations` (from `backend/`) calls the engine's `expire_due_batch` until nothing more is due (at most `--max-batches`, default 50, of `--batch-size`, default 200). There is no second expiry logic in the script.

- **Safe to repeat and to overlap.** Each batch is one transaction. Rows are locked with `FOR UPDATE SKIP LOCKED`, so a reservation that a user's action or another run is holding is skipped, not waited for; the next run takes it. The expiry and its notifications are committed together, and notifications are unique per reservation, kind and recipient, so a retry never notifies twice.
- **Failures.** A lost connection or any error rolls the whole batch back (nothing half-recorded) and the run exits 1. The next run retries the same reservations. Each transaction has a 10 s lock timeout and a 60 s statement timeout.
- **Stopping.** SIGTERM or Ctrl+C lets the current batch finish, then the run exits 2. The rest waits for the next run.
- **Schema.** If the database is not at the code's migration head, the run refuses (exit 1) and changes nothing.
- `--check` reports what is due and changes nothing.

**Environment.** The same as the API: `DATABASE_URL` and `JWT_SECRET_KEY` (the settings validate it at start-up even though the job issues no tokens). Optional: `RESERVATION_EXPIRY_BATCH_SIZE` (default 200, 1 to 1000). Use the same restricted database role as the API.

**Run locally.** `cd backend`, then `python -m app.scripts.expire_reservations --check` and `python -m app.scripts.expire_reservations` against your local database.

**Proposed schedule: every 15 minutes** (`*/15 * * * *`).
- Correctness does not depend on the schedule. It only sets how late the notifications and the recorded status can be: at most about 15 minutes, against 24-hour windows.
- A run with nothing due is one indexed query (`idx_reservation_respond_by`, `idx_reservation_expires_at`).
- More often (for example every 5 minutes) would keep a Neon compute that suspends after 5 idle minutes awake all the time, using free-plan compute hours. 15 minutes lets it sleep between runs. Check the Neon plan before choosing a shorter interval.

**Render Cron Job (not configured; to do after approval).**
- Create a **Cron Job** service from this repository: root directory `backend`, build command `pip install -r requirements.txt`, command `python -m app.scripts.expire_reservations`, schedule `*/15 * * * *` (UTC).
- Environment: the API's `DATABASE_URL`, `JWT_SECRET_KEY` and `APP_ENV=production`, ideally from a shared environment group so they cannot drift apart.
- To verify on the account first: whether the current Render plan includes Cron Jobs and what they cost (they are a separate service type from the free web service), the minimum interval and the maximum run time. The job finishes in seconds when little is due.
- Deploy order: migrations first, then the API, then the cron job. The job refuses to run against an outdated schema, so an early deploy is harmless.

**Monitoring.** Each run prints one JSON line per event to stdout, which is the run's log on Render:

- `reservation_expiry.start`;
- `reservation_expiry.batch`, one per batch, with `expired`, `unanswered`, `uncollected`, `notifications` and `duration_ms`;
- one closing line: `reservation_expiry.finish`, `.failed` (with the error class and SQLSTATE, never the message) or `.refused`.

The `.finish` line carries `outcome`, the totals, `duration_ms`, `due_before`, `remaining_due` and `already_processed`. Lines hold counts only: no names, phone numbers, references or emails.

What to watch:
- **A failed run:** a non-zero exit, which Render marks as a failed run; its log ends with `.failed` or `.refused`.
- **Repeated failures:** several failed runs in a row, or `--check` showing `due` growing.
- **A backlog:** `remaining_due` above 0 run after run, which means more due than `--max-batches` × `--batch-size`, or rows held by long transactions.

### Reservation endpoints and permissions

Reservations are addressed by their reference (`RX-` and 10 characters), never by database id. Request bodies reject unknown fields (422), so a client cannot send a status, actor, price, deadline or stock figure. Every change goes through the reservation engine.

| Endpoint | Who | Notes |
|---|---|---|
| `GET /reservations/options?location_id=&product_id=` | Anyone (signed in: also `own_pharmacy`) | Whether the medicine can be reserved at the branch, why not, its unit (`unit_version`) and maximum quantity. No stock figures. |
| `POST /reservations` | Any signed-in user (not at a pharmacy they work for) | 201 new, 200 for a retry with the same `client_request_id`. Needs `unit_version` (409 `unit_changed` if stale) and a phone (`contact_phone` or the account phone, else 422 `phone_required`). 20 new requests an hour per user (429). |
| `GET /reservations`, `GET /reservations/{reference}` | The patient who made it | Others get 404. Filter `status` (repeatable; past-deadline ones show as `expired`), `limit`/`offset`. |
| `POST /reservations/{reference}/cancel` | The patient | Pending or confirmed only. |
| `GET /organizations/{id}/reservations` | Active members of the pharmacy | Filters `location_id`, `status`, `submitted_from`/`submitted_to`, `reference`; `sort=newest` or `deadline`. Patient name and phone; the phone only while the reservation is open. |
| `GET /organizations/{id}/reservations/{reference}` | Active members | History, `respond_by` (response deadline) and `collect_by` (collection deadline), the branch's stock against allocations, the collection record. |
| `POST …/{reference}/confirm`, `…/decline` | Any role, approved pharmacy | Decline needs a `reason`. |
| `POST …/{reference}/cancel` | Owners and managers | Confirmed reservations only, with a `reason`. |
| `POST …/{reference}/collect` | Any role; `override` owners and managers | Body `{reference, override?}`: `reference` is the code the patient shows, typed by staff, and must match (422 `reference_mismatch`, nothing collected). Always the full quantity. 409 `stock_record_insufficient`, `stock_changed`, `expired`. |
| `GET /organizations/{id}/locations/{loc}/reservation-medicines` | Active members | Each medicine with a stock record at the branch: recorded, held, unallocated, kept back and reservable quantities, the limit per reservation, and whether patients can reserve it there now (or why not). |
| `PATCH /organizations/{id}/locations/{loc}` `{reservation_min_stock}` | Owners and managers (pharmacies only) | The branch minimum kept for walk-in customers. Staff 403, other organizations 404, suppliers 422. |
| `GET /catalogue/reservation-settings?q=&dispensing_class=&include_inactive=` | Platform admins | Every catalogue medicine with its reservation settings and `problems` (the admin Medicines tab). |
| `GET /catalogue/products/{pid}/reservation-settings` | Any signed-in user | Classification, unit, limit (`effective_max_quantity`), `ready`, and `problems` explaining why it cannot be reserved anywhere yet. |
| `PATCH /catalogue/products/{pid}/reservation-settings`, `GET …/history` | Platform admins | The catalogue is shared by every pharmacy, so only ApexRx admins classify medicines. |

- Patients see their personal notifications with `GET /notifications` (no `organization_id`); each reservation notification carries `reservation_reference`.
- A pharmacy's "New reservation request" notification counts as read for every member once the request no longer needs an answer (confirmed, declined, cancelled or past its response deadline). This is decided when listing; read state stays per user and no data is changed.
- The stock screen (`/organizations/{id}/inventory`) shows `allocated_quantity` (held), `available_to_reserve` (unallocated), `reservation_min_stock`, `reservable_quantity` and `reservation_shortfall`, and its `availability` filter uses stock minus what is held, like the status shown and public search. Public search never shows quantities.
- Platform admins have no access to reservations or patient phone numbers. Expiry and suspension have no endpoint.
- `RESERVATION_MAX_OPEN_PER_PATIENT` (default 3) caps a patient's open reservations.
- Browser checks (local backend and a disposable database only): `frontend/tests/e2e_pharmacy_reservations.py` covers the pharmacy workspace (access, groups, filters, actions, collection and override, shortfall, reservation settings and the branch minimum, notifications, suspension, languages, phone); `frontend/tests/e2e_reservations.py` covers the Reserve button, the sign-in handoff, submission and retries, errors, the list, details, cancellation, updates, isolation, the three languages and a 390px phone.

### Push notifications (patient app)

The patient mobile app (`apexrx-mobile`) receives a push notification when a pharmacy confirms, declines or cancels a reservation, when the pharmacy is suspended (`reservation_withdrawn`), and when a reservation expires. These are the patient notifications the reservation engine already records. Pushing happens afterwards and never inside those transactions, so a slow or unavailable push service can never block or undo a reservation change.

| Endpoint | Who | Notes |
|---|---|---|
| `PUT /push-devices` `{token, platform, locale}` | Patients | Registers an Expo push token (`ExponentPushToken[…]`) for this account. `platform` is `ios` or `android`; `locale` is `en`, `fr` or `rw` (the language of the texts). Idempotent. A token registered by another account moves to this one and only receives what happens from then on. At most `PUSH_MAX_DEVICES_PER_USER` (10) phones per account. |
| `POST /push-devices/remove` `{token}` | Any signed-in user | Called by the app on sign-out. Only removes the caller's own token. Always 204. |

How it works (`backend/app/services/push/`):
- **An outbox (`push_delivery`).** After a pharmacy confirms, declines or cancels, after an admin suspends a pharmacy (FastAPI background tasks), and after each batch of the expiry job, `deliver_pending` queues the recent patient notifications that have no outbox row yet. It then claims the pending rows (`FOR UPDATE SKIP LOCKED`, so two senders never send the same one) and sends one message per registered phone through the [Expo Push Service](https://docs.expo.dev/push-notifications/sending-notifications/). Each row ends as `sent`, `no_device`, `failed` (after 3 attempts while Expo was unreachable) or `given_up` (older than `PUSH_MAX_AGE_HOURS`).
- **Only new events.** A phone receives only notifications created after it was registered.
- **Privacy.** Texts show on lock screens and travel through Expo, Apple and Google, so they name only the pharmacy (and its branch) and the reservation reference. They never include the medicine, the quantity, the phone number or the pharmacy's reason; the patient opens the app for those. The data payload is the reference and kind only. Logs contain counts, never tokens or texts.
- **Clean-up.** Tokens that Expo reports as `DeviceNotRegistered` are deleted. Push receipts (Apple or Google refusing a message after Expo accepted it) are not checked yet.
- **Expiry pushes depend on the expiry job.** Expiries are recorded by the scheduled job, or when someone opens the reservation. Until that job is scheduled (see OPERATIONS.md), a patient learns of an expiry only when it is recorded.

Configuration: `PUSH_PROVIDER=expo` switches it on. Leaving it unset (the default) sends nothing and records nothing, and the in-app notifications are unchanged. `mock` is for development and tests and is refused in production. `EXPO_ACCESS_TOKEN` is only needed if "enhanced security for push" is enabled in the Expo dashboard. The Kinyarwanda texts (`app/services/push/messages.py`) need a native speaker's review, like the app's own.

Tests: `tests/test_push_notifications.py` (database, with the mock provider) and `tests/test_push_expo.py` (the HTTP adapter against a fake transport; nothing reaches Expo).

## Frontend and Backend Integration

Run the frontend and backend in separate terminals during local development. CORS allows `http://127.0.0.1:5501` and `http://localhost:5501` by default; change it with `CORS_ORIGINS`.

All frontend requests go through `frontend/js/api.js` (`window.ApexAPI`):

- It reads the backend address from `js/config.js`.
- It turns error responses into `ApiError` objects that carry a readable message.
- It keeps the access token in `sessionStorage`, so the token is cleared when the tab closes.
- Requests time out after 45 seconds (a sleeping free Render instance can take that long to wake).

See `/docs` on the backend for the full request and response schemas.

## Deployment (test environment)

**Operations runbook:** [OPERATIONS.md](OPERATIONS.md) covers the database roles, backups and recovery, the deployment order for the reservation release (with fix-forward), health checks, monitoring, infrastructure limits and the security checklist.

The test deployment uses free tiers only.

### Database migrations: always before the code

The service doesn't run migrations by itself: Render only starts `uvicorn`. The ORM models always expect the latest schema. **If code is deployed before its migration has been applied, sign-in, registration, the dashboards and admin fail with 503 "A database error occurred".**
- This happens even with `PHONE_VERIFICATION_REQUIRED=false`, because every query that loads a user selects the new columns. Public search keeps working.
- `/health` returns **503** with "Database schema is not up to date … run `alembic upgrade head`", and the startup log says the same.
- Optional safety net: if Render's **Health Check Path** is set to `/health`, Render won't switch traffic to a new deploy whose database hasn't been migrated.

These are three separate actions:

| Action | What it changes | How |
|---|---|---|
| **Apply a migration** | The database structure only | `alembic upgrade head`, run from your machine against the database |
| **Deploy application code** | What Render runs | Merging to `main` (Render deploys automatically) |
| **Turn mandatory email verification on or off** | Whether registering an organization needs a verified email | `EMAIL_VERIFICATION_REQUIRED` on Render. Leave it unset (false) while email is disabled |

**Safe order for the testing environment** (for example, PR #24 and migration `c4d1e8f2a9b7`):
1. **Back up.** In Neon, open **Branches → Create branch** from the testing branch (for example `pre-c4d1e8f2a9b7`). That gives you an instant copy you can restore.
2. **Record the counts before** (read-only, Neon SQL Editor):
   ```sql
   SELECT version_num FROM alembic_version;  -- expect a6f0c2d9e1b4
   SELECT (SELECT count(*) FROM app_user) AS users, (SELECT count(*) FROM organization) AS orgs,
          (SELECT count(*) FROM location) AS locations, (SELECT count(*) FROM product_offer) AS offers;
   ```
3. **Apply the migration** from your machine, with a role that can change the schema (not the read-only role):
   ```bash
   cd backend
   DATABASE_URL="postgresql+psycopg://<owner role>:<password>@<host>/<db>?sslmode=require" alembic upgrade head
   DATABASE_URL="..." alembic current        # must print: c4d1e8f2a9b7 (head)
   ```
   The migration is additive: two nullable columns on `app_user`, plus the new `phone_verification` table. The code currently deployed keeps working on the new schema (verified locally), so this step causes no downtime.
4. **Verify** in the Neon SQL Editor:
   ```sql
   SELECT version_num FROM alembic_version;                -- c4d1e8f2a9b7
   SELECT count(*) FROM app_user WHERE verified_phone IS NOT NULL;   -- 0: existing rows untouched
   SELECT to_regclass('phone_verification');                -- phone_verification
   ```
   Re-run the counts from step 2. They must be identical.
5. **Email:** nothing to configure. Leave `EMAIL_PROVIDER` and `EMAIL_VERIFICATION_REQUIRED` unset (see [Email: temporarily disabled](#email-temporarily-disabled)), and remove any old `SMS_*`, `OTP_*`, `PHONE_VERIFICATION_REQUIRED`, `GMAIL_*`, `RESEND_API_KEY`, `BREVO_API_KEY` or `EMAIL_FROM_*` variables.
6. **Deploy the code** by merging the PR. Then `GET /health` must return 200 with `"schema": "up to date"`. Check that sign-in and patient search work.

**Rolling back:**
- Revert or redeploy the previous code first. The previous code works on the new schema.
- Only if the schema itself must go, run `alembic downgrade a6f0c2d9e1b4`. That drops `phone_verification` and the two columns, so verification records are lost. Alternatively, restore the Neon branch from step 1.

### Database: Neon

1. Create a Neon project and copy its connection string. Change the scheme to `postgresql+psycopg://` and keep `?sslmode=require`.
2. From your machine, run the migrations against it once, then create an admin:

   ```bash
   cd backend
   DATABASE_URL="postgresql+psycopg://...neon.tech/...?sslmode=require" alembic upgrade head
   DATABASE_URL="..." python -m app.scripts.create_admin --email you@example.com --name "Your Name"
   ```

### Backend: Render

Create a web service with root directory `backend`.

| Setting | Value |
|---|---|
| Build command | `pip install -r requirements.txt` |
| Start command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Environment | `DATABASE_URL` (Neon), `JWT_SECRET_KEY` (**at least 32 random characters**, or the service will not start), `APP_ENV=production` (also the default), no email variables (email is disabled; see [Email: temporarily disabled](#email-temporarily-disabled)), `CORS_ORIGINS` (must include the Netlify URL, for example `https://your-site.netlify.app`), `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_BUCKET_NAME=organization-documents`. Leave `TRUSTED_CLIENT_IP_HEADER` unset unless `tools/render-ip-check` has verified a header |

Limits of the free plan:

- The service sleeps after about 15 minutes without traffic. The first request after that can take up to a minute while it wakes, so it may time out in the browser: retry it.
- The disk is not persistent. That is why verification documents are stored in Supabase Storage. Without the `SUPABASE_*` variables, the backend falls back to local disk, and uploads are lost on the next restart. The first document upload or download logs which storage is in use (`Document storage: Supabase bucket ...`), and `python -m app.scripts.check_storage` checks it directly.

### Documents: Supabase Storage

1. In the Supabase dashboard, open **Storage** and create the bucket `organization-documents`. Leave **Public bucket off**. No storage policies are needed, because only the backend accesses the bucket, using the secret key.
2. Copy the **Project URL** and a **secret key** from **Project Settings → API Keys**, and set them on Render as `SUPABASE_URL` and `SUPABASE_SECRET_KEY`. Never put them in the frontend or in the repository.

### Frontend: Netlify

Deploy the repository with publish directory `frontend` and no build command. `frontend/js/config.js` already points to the Render backend; change it there if the backend URL changes.

### Test data

A new database has no medicines or pharmacies, so searches return nothing. Either:

- Run `python -m app.scripts.seed_demo` against a **local** database (fake data only; it refuses remote databases by default), or
- Add real data through the API: an admin creates catalogue drugs and products, then approved pharmacies record their stock and prices per branch.

Patient search shows only **approved** pharmacies, **active** locations and **listed** offers. By default it returns `in_stock` and `low_stock` results.

## Development Roadmap

- Stock batches (batch number, expiry date) in the API, so the dashboards' expiry tracking can be connected.
- Patient ordering, and forecasting from real order history.
- A catalogue import script for loading real medicine data.
- Re-enable email with a provider (verification, password reset, invitation emails), and an admin tool to help users who forget their password.
- Subscription plans and Mobile Money payments (not part of registration today).
- PostGIS for distance search at scale (bounding-box and haversine search is used today).
- Email or SMS copies of in-app notifications, and real-time delivery (WebSockets) instead of polling if message volume grows.
