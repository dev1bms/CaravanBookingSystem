# CLAUDE.md — Caravan Day (Caravan Booking System)

This file is the build contract. Read it fully before writing any code. Follow the staged
workflow and **stop at every Verification Gate** until it passes before moving on.

---

## 0. How to work on this project (read first)

**Workflow (mandatory, staged):** discovery → planning → implementation → review per phase.
Do NOT build all phases in one uninterrupted run. After each phase, run its **Verification Gate**
and only continue if it passes. If a gate fails, fix it before proceeding — never accumulate
breakage across phases.

**Rules:**
- Work phase by phase, in order (Phase 0 → 9). Commit at the end of each passing phase.
- Before any **destructive action** (dropping DB, deleting migrations, `--no-input` flush,
  rewriting existing files wholesale), STOP and ask for explicit confirmation. Explain what and why.
- Prefer small, readable, well-named code over cleverness. Add docstrings on services and models.
- Never run `migrate` until `AUTH_USER_MODEL` is set (Phase 0/1). This is the single most costly mistake.
- Use English for code identifiers; Arabic is the UI default language (see i18n).
- Keep secrets in `.env` (never commit). Provide `.env.example`.
- After each phase, output a short summary: what was built, gate result, files changed, next phase.

**Tech stack (fixed):** Python 3.12, Django 5.x, PostgreSQL, Django Templates + Tailwind CSS (CDN
in dev is fine), HTMX + Alpine.js for interactivity, Django Admin as the initial admin panel,
pytest + pytest-django for tests. Timezone `Asia/Muscat`. Currency: Omani Rial (OMR).

---

## 1. Project summary

A bilingual (Arabic default RTL / English) website to browse and book caravans for the Salalah
Khareef season. Audience: families, couples, youth. Customers pick a caravan and a time slot for a
date; admin confirms or rejects bookings. A deposit is collected and later refunded. Customers can
review caravans after their booking ends.

**MVP scope (what we build now):** caravans CRUD (admin), browse/details pages, the booking engine
with **strict no-double-booking guarantees**, deposit lifecycle, customer accounts, manual payment
(cash / bank transfer), WhatsApp notification via `wa.me` link, reviews, a custom admin dashboard,
i18n/RTL, responsive layout, tests, and deployment notes.

**Deferred (build the seams now, integrate later):** automated WhatsApp (Business API / Twilio),
Apple Pay via a payment gateway (Thawani / Stripe). Design models/services so these can be plugged
in without rework, but DO NOT implement the third-party integrations now.

---

## 2. Domain rules (the heart of the system — get these exactly right)

### 2.1 Time slots
Three fixed daily periods per caravan:
- `P1` Morning — 07:00–11:00
- `P2` Day — 12:00–20:00
- `P3` Night — 21:00 until overnight

Booking can be a **single period** (one of P1/P2/P3) or a **full day** (all three).

### 2.2 Pricing (admin-editable, stored in settings)
- One period = **20 OMR**
- Full day = **50 OMR**
- Deposit (held at booking) = **10 OMR**, refunded after checkout if clean & undamaged.

### 2.3 No double-booking (CRITICAL — implement all three layers)
This is the most important correctness requirement. A caravan booked for a given (date, period)
must NOT be bookable again by anyone — but the **same period on a different caravan stays free**.

**Decompose bookings into atomic slot rows.** Do NOT store "full day" as one ambiguous row.
- `BookedSlot` = one row per (caravan, date, period).
- Single-period booking → 1 slot row. Full-day booking → 3 slot rows (P1, P2, P3).
- This makes "full day vs single period" conflicts disappear automatically: a full day occupies all
  three periods, so any single-period booking that day collides with no special logic.

**Layer 1 — Atomic model** (`BookedSlot` with `is_active`).
**Layer 2 — DB-enforced partial unique constraint** on `(caravan, date, period)` WHERE `is_active=True`.
  On PostgreSQL this becomes a partial unique index — it is the ONLY thing that actually prevents a
  double booking under concurrency. Cancelling/rejecting sets `is_active=False`, which frees the slot
  (the constraint ignores inactive rows) while keeping history.
**Layer 3 — Transactional creation** wrapped in `transaction.atomic()`; catch `IntegrityError` and
  raise a clean `BookingConflict` with a user-friendly message. Use `bulk_create` for the slot rows
  so that if ANY of the three full-day periods collides, the whole transaction rolls back (no partial
  booking, no orphan rows). Do NOT use `ignore_conflicts=True`.

Add a real **concurrency test**: two parallel attempts to book the same slot → exactly one succeeds,
the other raises `BookingConflict`. The constraint must be proven, not just present.

### 2.4 Hold policy (PENDING locks the slot)
A submitted (PENDING) booking **immediately locks** its slots (they show as unavailable), so two
customers can't both grab the same period. Add a configurable expiry (`BOOKING_HOLD_MINUTES`,
default 30) after which an unconfirmed/abandoned PENDING booking is released (its slots set
`is_active=False`). Implement the release as a management command `release_expired_holds` (callable
by cron later). Admin confirmation (CONFIRMED) makes the booking permanent.

### 2.5 Booking lifecycle (state machine)
`Booking.status`: `PENDING → CONFIRMED | REJECTED` (and `CANCELLED`, `COMPLETED`).
Allowed transitions only:
- PENDING → CONFIRMED (admin), PENDING → REJECTED (admin), PENDING → CANCELLED (customer/admin, before start)
- CONFIRMED → CANCELLED (admin), CONFIRMED → COMPLETED (after checkout)
Rejection/cancellation deactivates the booking's slots (frees them).
Slots are active for PENDING and CONFIRMED; inactive otherwise.

### 2.6 Deposit lifecycle
`Booking.deposit_status`: `HELD → REFUNDED | FORFEITED`. Default HELD on creation. Admin sets
REFUNDED (clean) or FORFEITED (damage) after COMPLETED. Track in admin and customer history.

### 2.7 Reviews
A customer may review a caravan **only after** their booking on it reaches `COMPLETED`. One review
per booking (OneToOne). Fields: rating 1–5, comment. `is_approved` (admin moderation) controls
public visibility. Show approved reviews + average rating on the caravan detail page.

### 2.8 Two booking flows (UX) — same data, two query angles
Support both; **Flow B is the primary path**:
- **Flow A** (date/time first → available caravans): user picks date + period, see caravans free then.
- **Flow B** (caravan first → available times): user picks a caravan, see its free periods for a date.
On conflict, **suggest alternatives**: other periods for the same caravan, and other caravans for the
same period. Provide both as service functions (see 6.2) and surface them in the UI.

---

## 3. Apps & project layout

```
caravan_day/
├── config/                 # settings package, urls, wsgi/asgi
│   ├── settings/           # base.py, dev.py, prod.py
│   ├── urls.py
│   └── wsgi.py
├── apps/
│   ├── accounts/           # custom User (AbstractUser + phone)
│   ├── caravans/           # Caravan, Amenity, CaravanImage
│   ├── bookings/           # Period, Booking, BookedSlot, services, hold cmd
│   ├── reviews/            # Review
│   └── core/               # SiteSettings (singleton), home, contact, shared
├── templates/              # base.html + per-app templates (RTL-aware)
├── static/                 # css/js/img
├── locale/                 # ar, en translations
├── tests/                  # or per-app tests/
├── manage.py
├── .env.example
├── requirements.txt
├── README.md
└── docker-compose.yml      # postgres for local dev (optional but provide)
```

---

## 4. Data model (authoritative)

**accounts.User(AbstractUser):** add `phone = CharField` (required for WhatsApp), optional `whatsapp`.
Set `AUTH_USER_MODEL = "accounts.User"` BEFORE the first migration.

**caravans.Amenity:** `name`, `name_en`, optional `icon`.
**caravans.Caravan:** `name`, `name_en`, `slug`, `description`, `description_en`, `location` (text),
optional `latitude`/`longitude`, `amenities` (M2M Amenity), `is_active` (bool), timestamps.
**caravans.CaravanImage:** FK Caravan, `image`, `is_primary` (bool), `order` (int).

**bookings.Period (TextChoices):** P1/P2/P3 as in 2.1, with bilingual labels.
**bookings.Booking:** FK `user`, FK `caravan` (PROTECT), `date`, `booking_type` (`PERIOD`|`FULL_DAY`),
`status`, `deposit_status`, `total_price` (Decimal), `deposit_amount` (Decimal), `customer_name`,
`customer_phone`, `payment_method` (`CASH`|`BANK_TRANSFER`; leave room for `APPLE_PAY` later),
`hold_expires_at` (datetime, nullable), `created_at`. Helper props: `periods` (the period codes),
`is_full_day`, transition methods that enforce 2.5.
**bookings.BookedSlot:** FK `booking` (CASCADE), FK `caravan` (PROTECT), `date`, `period`,
`is_active` (default True). Meta: partial `UniqueConstraint(caravan, date, period)` WHERE
`is_active=True`; index `(caravan, date, is_active)`. (See 2.3.)

**reviews.Review:** OneToOne `booking`, FK `caravan` (denormalized for listing), `rating` (1–5,
validators), `comment`, `is_approved` (default False), `created_at`.

**core.SiteSettings (singleton):** prices (`price_period`, `price_full_day`, `deposit_amount`),
`whatsapp_number`, `instagram_url`, `tiktok_url`, `contact_email`, `contact_phone`, `bank_details`
(text), `hold_minutes`. Provide a `load()` classmethod returning the single row. Seed defaults
(20/50/10, hold 30).

Use `Decimal` for all money. Never float.

---

## 5. Pages & routes (MVP)

| Route | Page | Notes |
|------|------|------|
| `/` | Home | hero, featured caravans, CTA, social links |
| `/caravans/` | Caravan list | cards, **filter by date + period** (Flow A entry) |
| `/caravans/<slug>/` | Caravan detail | gallery, amenities, location, availability, reviews, **Book** (Flow B entry) |
| `/caravans/<slug>/availability/` | Availability | calendar of available/unavailable periods (HTMX) |
| `/book/<slug>/` | Booking | pick date + period/full-day, customer info, price+deposit summary; alternatives on conflict |
| `/book/<id>/payment/` | Payment | choose method (cash/bank transfer); show bank details; confirm → PENDING + WhatsApp link |
| `/accounts/login/`, `/accounts/signup/`, `/accounts/` | Auth + customer area | customer sees own bookings & statuses |
| `/contact/` | Contact | form, contact details, social links, map embed |
| `/dashboard/` | Admin dashboard | custom staff dashboard (Phase 8); Django Admin available from Phase 1 |

All pages: responsive (mobile/tablet/desktop), Arabic RTL default with EN toggle.
Availability and booking interactions use HTMX (no full SPA). Show available vs unavailable clearly.

---

## 6. Services (put booking logic in `bookings/services.py`, not in views)

### 6.1 Creation (atomic, conflict-safe)
```python
class BookingConflict(Exception): ...

def create_booking(*, user, caravan, date, booking_type, customer_name, customer_phone,
                   payment_method) -> Booking:
    periods = ["P1","P2","P3"] if booking_type == "FULL_DAY" else [<selected single period>]
    # compute price + deposit from SiteSettings
    # transaction.atomic(): create Booking(PENDING, hold_expires_at=now+hold_minutes),
    #   bulk_create BookedSlot rows; except IntegrityError -> raise BookingConflict(<friendly msg>)
```

### 6.2 Availability + alternatives
```python
def taken_periods(caravan, date) -> set[str]: ...        # active slots' period codes
def available_periods(caravan, date) -> list[str]: ...   # Flow B
def available_caravans(date, period): ...                # Flow A (queryset)
def suggest_alternatives(caravan, date, periods):        # on conflict
    # -> {"other_periods": available_periods(caravan,date),
    #     "other_caravans": available_caravans(date, periods[0])}
```

### 6.3 Lifecycle + hold
- `confirm(booking)`, `reject(booking)`, `cancel(booking)`, `complete(booking)` enforcing 2.5 and
  freeing slots where required.
- `release_expired_holds()` used by the management command (2.4).

Keep all money math in services using `SiteSettings`. Views call services; templates render results.

---

## 7. Phased build plan + Verification Gates

> After each phase: run the gate, then `git add -A && git commit -m "<phase>: <summary>"`.
> If a gate fails, fix before continuing. Report status after every phase.

### Phase 0 — Project setup
- venv, `requirements.txt` (django, psycopg2-binary, python-dotenv, pytest, pytest-django,
  django-extensions optional). `startproject config .`. Split settings (base/dev/prod). `.env`+example.
- Configure PostgreSQL, `TIME_ZONE="Asia/Muscat"`, `USE_TZ=True`, i18n (ar default, en), static/media.
- Create the five apps under `apps/`.
- **GATE 0:** `python manage.py check` passes; `pytest` runs (0 tests OK); dev server starts. NO migrate yet.

### Phase 1 — Models + Django Admin (backend first)
- Implement `accounts.User` and set `AUTH_USER_MODEL` **before** first migration.
- Implement caravans, bookings (incl. the partial unique constraint), reviews, core.SiteSettings.
- `makemigrations && migrate`. Register all models in Django Admin (inline images, list filters).
- Seed: SiteSettings defaults + a `seed_caravans` command creating 10 sample caravans w/ amenities.
- **GATE 1:** migrations apply cleanly; admin lists/edits all models; constraint exists in DB
  (verify: inserting a duplicate active slot raises IntegrityError). Write a model test for the constraint.

### Phase 2 — Public read-only pages
- `base.html` (RTL, Tailwind, header/footer, social links from SiteSettings), home, caravan list,
  caravan detail (gallery, amenities, location). Read-only; no booking yet.
- **GATE 2:** pages render with seeded data on mobile + desktop widths; no template errors.

### Phase 3 — Booking engine (the core) ⚠️
- `bookings/services.py` per section 6. Availability page with HTMX calendar. Booking page:
  date + period/full-day selection, customer info, live price+deposit summary, alternatives on conflict.
  Implement hold (PENDING locks slots, `hold_expires_at`) + `release_expired_holds` command.
- **GATE 3 (most important):** tests pass, including:
  (a) single-period booking blocks that period only; (b) full-day blocks all three;
  (c) full-day conflicts with an existing single period; (d) same period on another caravan is free;
  (e) **concurrency test**: two parallel bookings of the same slot → one success, one `BookingConflict`;
  (f) expired hold releases slots. Do not proceed until all green.

### Phase 4 — Customer accounts
- signup/login/logout, customer area listing own bookings with status + deposit status.
- **GATE 4:** a user can register, log in, book, and see the booking in their area; auth tests pass.

### Phase 5 — Payment (manual now)
- Payment page: choose CASH or BANK_TRANSFER; show bank details from SiteSettings; confirm → booking
  becomes PENDING and a **WhatsApp `wa.me` link** is generated with prefilled booking details.
  Leave a clear extension point (`payments/` service interface) for Apple Pay/gateway later. Do NOT
  integrate any gateway now.
- **GATE 5:** completing the flow creates a PENDING booking and a correct wa.me link; admin can confirm/reject.

### Phase 6 — WhatsApp notification (manual link MVP)
- Centralize message templating (booking confirmed/rejected → wa.me link or copy-paste text).
  Provider-agnostic interface so Business API/Twilio can replace it later.
- **GATE 6:** correct message text + link generated on status changes; interface documented.

### Phase 7 — Reviews
- After-COMPLETED review form (1–5 + comment), one per booking; admin moderation; show approved
  reviews + average rating on detail page.
- **GATE 7:** review allowed only post-COMPLETED; unapproved hidden publicly; review tests pass.

### Phase 8 — Custom admin dashboard + finishing
- `/dashboard/` (staff-only): current & past bookings, accept/reject/cancel/complete, deposit
  refund/forfeit, caravans CRUD shortcuts, price management (edit SiteSettings), customers list,
  reviews moderation. Wire social links. Complete i18n (ar/en) with RTL/LTR switch. Polish responsive.
- **GATE 8:** staff can run the full operational loop from the dashboard; language toggle works; layout clean on mobile.

### Phase 9 — Tests + deployment
- Raise coverage on services/lifecycle/constraints. Add README (setup, env vars, seed, run, test,
  cron for `release_expired_holds`). Provide Nginx + gunicorn + SSL deployment notes and prod settings
  (DEBUG off, ALLOWED_HOSTS, static via WhiteNoise or Nginx, secure cookies).
- **GATE 9:** `pytest` green; `python manage.py check --deploy` reviewed; README lets a fresh dev run it end-to-end.

---

## 8. Definition of done
- All gates passed; tests green; no double-booking provable by the concurrency test.
- Arabic RTL default with working EN toggle; responsive on mobile/tablet/desktop.
- Admin can: manage caravans, prices, bookings (accept/reject/cancel/complete), deposits, customers,
  reviews; both booking flows work with alternative suggestions; manual payment + wa.me notification work.
- Deferred integrations (Apple Pay/gateway, automated WhatsApp) are cleanly stubbed behind interfaces,
  documented as next steps — not implemented.

## 9. Guardrails (repeat)
- Stop at every Verification Gate. Don't skip ahead.
- Confirm before destructive actions. Treat data with care.
- Money = Decimal. Timezone = Asia/Muscat. Secrets in .env.
- Never `migrate` before `AUTH_USER_MODEL` is set.
- The partial unique constraint is non-negotiable — never replace it with Python-only checks.
- Commit per phase with a clear message and a short status summary.
