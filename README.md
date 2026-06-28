# Caravan Day — Caravan Booking System

A bilingual (Arabic-default RTL / English) website to browse and book caravans for the
**Salalah Khareef** season. Customers pick a caravan and a time slot for a date; staff
confirm or reject bookings. A refundable deposit is collected, and customers can review a
caravan after their booking completes.

Built with **Django 6 + Django Templates + Tailwind (CDN) + HTMX + Alpine.js**. Currency is
the Omani Rial (OMR, 3 decimals); timezone is `Asia/Muscat`.

> **Stack note:** dev runs on **SQLite** (zero-config). The schema and code are
> PostgreSQL-ready — set `DB_ENGINE=postgres` to switch (see below). The critical
> no-double-booking guarantee uses a partial unique index that works on both.

---

## Features

- Browse caravans (cards, gallery, amenities, location/map, reviews + average rating).
- **Two booking flows:** pick a date+period to see free caravans (Flow A), or pick a caravan
  to see its free periods (Flow B). Alternatives suggested on conflict.
- **Strict no-double-booking** via atomic slot rows + a DB partial unique constraint, proven
  by a real concurrency test.
- Booking hold (PENDING locks slots for `hold_minutes`, auto-released by a management command).
- Deposit lifecycle (HELD → REFUNDED / FORFEITED) and booking lifecycle state machine.
- Customer accounts (signup/login, "my bookings").
- Manual payment (cash / bank transfer) + a prefilled WhatsApp `wa.me` link.
- Reviews (after completion, one per booking, admin-moderated).
- Custom **staff dashboard** (`/dashboard/`) for the full operational loop.
- Django Admin for power users.
- i18n: Arabic default (RTL) with an English toggle; full Arabic translation catalog.

---

## Quick start (local dev)

Requires Python 3.12+ (tested on 3.14). A virtualenv at `.venv` is assumed.

```bash
# 1. Install dependencies
.venv/bin/python -m pip install -r requirements.txt

# 2. Environment
cp .env.example .env            # then edit SECRET_KEY etc.

# 3. Database (SQLite by default) + seed data
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_caravans        # SiteSettings + 10 sample caravans
.venv/bin/python manage.py createsuperuser      # for /admin and /dashboard

# 4. Run
.venv/bin/python manage.py runserver
```

Visit:
- `/` — home (Arabic by default)
- `/caravans/` — browse & book
- `/accounts/login/`, `/accounts/signup/` — customer area
- `/dashboard/` — staff dashboard (staff users)
- `/admin/` — Django admin

---

## Project layout

```
config/            settings package (base/dev/prod), urls, wsgi/asgi
apps/
  core/            SiteSettings singleton, home/contact, staff dashboard, middleware
  accounts/        custom User (AbstractUser + phone), auth views
  caravans/        Amenity, Caravan, CaravanImage, public pages, availability endpoint
  bookings/        Period, Booking, BookedSlot, services.py (booking engine), payments,
                   notifications (WhatsApp), management commands
  reviews/         Review (post-completion, moderated)
templates/         base.html + per-app templates (RTL-aware)
locale/ar/         Arabic translation catalog
```

The booking business logic lives in **`apps/bookings/services.py`** — views call services,
templates render the result.

---

## Domain rules (essentials)

- **Time slots:** P1 Morning 07:00–11:00, P2 Day 12:00–20:00, P3 Night from 21:00.
  Book a single period or a full day (all three).
- **Pricing** (admin-editable in SiteSettings): period 20 OMR, full day 50 OMR, deposit 10 OMR.
- **No double-booking (3 layers):** atomic `BookedSlot` rows → DB partial unique constraint on
  `(caravan, date, period) WHERE is_active=True` → transactional `bulk_create` that rolls back
  the whole booking on any conflict and raises `BookingConflict`.
- **Hold:** a PENDING booking locks its slots immediately and expires after `hold_minutes`.
- **Lifecycle:** `PENDING → CONFIRMED | REJECTED | CANCELLED`, `CONFIRMED → CANCELLED | COMPLETED`.
  Slots are active only while PENDING/CONFIRMED.
- **Reviews:** allowed only after a booking is COMPLETED, one per booking, hidden until approved.

---

## Tests

```bash
.venv/bin/python -m pytest          # uses config.settings.test (file-based SQLite)
```

The suite includes the **concurrency test** (two parallel bookings of the same slot → exactly
one succeeds, the other raises `BookingConflict`). It requires a file-based test DB (configured
in `config/settings/test.py`), since in-memory SQLite is not shared across threads.

---

## Internationalisation

Arabic is the default UI language (RTL); English is available via the header toggle.
`DefaultLanguageMiddleware` pins Arabic for visitors who have not chosen a language (so the
default does not depend on the browser's `Accept-Language`).

Update translations after changing UI strings:

```bash
python manage.py makemessages -l ar --ignore='.venv/*'
# edit locale/ar/LC_MESSAGES/django.po
python manage.py compilemessages -l ar
```

(gettext must be installed: `brew install gettext`.)

---

## Management commands

```bash
python manage.py seed_caravans          # idempotent: SiteSettings + amenities + 10 caravans
python manage.py release_expired_holds  # free slots of expired PENDING bookings
```

**Release expired holds on a schedule** (cron, every 5 minutes):

```cron
*/5 * * * * cd /srv/caravan_day && /srv/caravan_day/.venv/bin/python manage.py release_expired_holds >> /var/log/caravan/holds.log 2>&1
```

---

## Deferred integrations (extension seams)

These are intentionally **not** implemented, but the seams exist:

- **Payment gateway (Apple Pay / Thawani / Stripe):** add a `PaymentProvider` in
  `apps/bookings/payments.py` (override `is_manual=False`, implement `initiate(booking)`).
- **Automated WhatsApp (Business API / Twilio):** add a `Notifier` in
  `apps/bookings/notifications.py` and return it from `get_notifier()`. Message templates are
  already centralised.

---

## Deployment (production)

See [DEPLOYMENT.md](DEPLOYMENT.md) for the full Nginx + gunicorn + SSL guide. In short:

```bash
export DJANGO_SETTINGS_MODULE=config.settings.prod
export SECRET_KEY="<a long random value>"
export ALLOWED_HOSTS="example.com,www.example.com"
export DB_ENGINE=postgres DB_NAME=... DB_USER=... DB_PASSWORD=... DB_HOST=... DB_PORT=5432

pip install -r requirements.txt "gunicorn>=22.0" "psycopg[binary]>=3.2"
python manage.py migrate
python manage.py compilemessages -l ar
python manage.py collectstatic --noinput
python manage.py check --deploy        # review warnings
gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3
```

`config/settings/prod.py` turns off DEBUG, requires `SECRET_KEY`/`ALLOWED_HOSTS`, serves static
files via WhiteNoise, and enables SSL redirect, HSTS, and secure cookies.

---

## Environment variables

| Variable | Default | Notes |
|---|---|---|
| `SECRET_KEY` | dev fallback | **Required in prod.** Long random value. |
| `DEBUG` | `False` (base) | `dev.py` sets True. |
| `DB_ENGINE` | `sqlite` | Set `postgres` to use PostgreSQL. |
| `DB_NAME`/`DB_USER`/`DB_PASSWORD`/`DB_HOST`/`DB_PORT` | — | PostgreSQL connection. |
| `BOOKING_HOLD_MINUTES` | `30` | Seeds `SiteSettings.hold_minutes`. |
| `ALLOWED_HOSTS` | — | Comma-separated; required in prod. |
| `SECURE_SSL_REDIRECT` | `True` (prod) | Disable only behind a TLS-terminating proxy without redirect. |
