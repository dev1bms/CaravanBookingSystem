# Caravan Day — Caravan Booking System

A bilingual (Arabic-default RTL / English) website to **browse and book caravans** for the
**Salalah Khareef** season. Customers pick a caravan and a time slot for a date; staff confirm
or reject bookings. A refundable deposit is collected, and customers can review a caravan after
their stay.

Built with **Python + Django 6 + Tailwind CSS + HTMX + Alpine.js**. Currency is the Omani Rial
(OMR); timezone is `Asia/Muscat`.

> **No database setup needed to start.** Development runs on **SQLite**, a tiny file-based
> database that's created automatically — you don't have to install anything extra. (The code is
> also PostgreSQL-ready for production; see [DEPLOYMENT.md](DEPLOYMENT.md).)

---

## What's inside

- Browse caravans — gallery, amenities, location/map, reviews & average rating.
- Book a caravan for a morning / day / night period, or the whole day.
- **Strict no-double-booking** (the same slot can never be booked twice).
- Customer accounts ("my bookings"), manual payment (cash / bank transfer) + a ready-to-send
  WhatsApp message link.
- Reviews after your stay (admin-approved).
- A staff **dashboard** to run the day-to-day operations, plus the Django admin.
- Arabic by default (right-to-left) with a one-click English toggle.

---

## 🚀 Run it on your computer (step by step)

This guide is written for **beginners**. Follow the steps in order. Commands are shown for
**macOS / Linux** and for **Windows** — use the ones for your system.

### Step 1 — Install Python

You need **Python 3.12 or newer**.

1. Check if you already have it. Open a terminal (macOS: *Terminal* app · Windows: *PowerShell*)
   and run:

   ```bash
   python3 --version      # macOS / Linux
   python --version       # Windows
   ```

   If you see `Python 3.12.x` (or higher), you're good. If you get an error or an older version,
   download and install Python from **https://www.python.org/downloads/**.

   > **Windows tip:** during installation, tick the box **"Add Python to PATH"**. This lets you
   > run `python` from any terminal.

### Step 2 — Get the project on your computer

If you already have the project folder, just open a terminal **inside that folder** and skip
ahead. Otherwise, if you have the repository link:

```bash
git clone <REPOSITORY_URL>
cd CaravanBookingSystem
```

(If you don't have Git, you can download the project as a ZIP, unzip it, then `cd` into the
folder.)

### Step 3 — Create a "virtual environment"

A virtual environment is a private folder that holds this project's libraries so they don't mix
with the rest of your system. Create one called `.venv`:

```bash
python3 -m venv .venv      # macOS / Linux
python -m venv .venv       # Windows
```

Now **activate** it (do this every time you work on the project):

```bash
source .venv/bin/activate        # macOS / Linux
.venv\Scripts\Activate.ps1       # Windows (PowerShell)
```

After activating, your terminal prompt shows `(.venv)` at the start. From now on, `python` and
`pip` point to this environment.

> To leave the environment later, just type `deactivate`.

### Step 4 — Install the project's libraries

```bash
pip install -r requirements.txt
```

This installs Django and the other tools the project needs. It runs once (and again only if the
libraries change).

### Step 5 — Create your settings file

The project reads some settings from a file called `.env`. Copy the provided example:

```bash
cp .env.example .env       # macOS / Linux
copy .env.example .env     # Windows
```

The default values are fine for running locally — you don't need to change anything to get
started.

### Step 6 — Set up the database and add sample data

```bash
python manage.py migrate          # creates the database tables
python manage.py seed_caravans    # adds settings + 10 sample caravans
```

`migrate` creates the SQLite database file (`db.sqlite3`) automatically.

### Step 7 — Create your admin account

This account lets you into the staff dashboard and the Django admin:

```bash
python manage.py createsuperuser
```

It will ask for a username and password (the email is optional). Remember them!

### Step 8 — Start the website

```bash
python manage.py runserver
```

Leave this running. You'll see a message like `Starting development server at
http://127.0.0.1:8000/`.

### Step 9 — Open it in your browser

Go to **http://127.0.0.1:8000/**

| Page | Address |
|---|---|
| Home | http://127.0.0.1:8000/ |
| Browse & book caravans | http://127.0.0.1:8000/caravans/ |
| Sign up / log in | http://127.0.0.1:8000/accounts/login/ |
| **Staff dashboard** (log in with your admin account) | http://127.0.0.1:8000/dashboard/ |
| Django admin | http://127.0.0.1:8000/admin/ |

To stop the server, go back to the terminal and press **Ctrl + C**.

### Coming back later

Next time you want to run the project, you only need two commands:

```bash
source .venv/bin/activate   # (Windows: .venv\Scripts\Activate.ps1)
python manage.py runserver
```

---

## 🛠️ Common problems

| Problem | Fix |
|---|---|
| `python` / `pip` "command not found" | Make sure Python is installed and (on Windows) "Add to PATH" was ticked. Try `python3` instead of `python` on macOS/Linux. |
| `.venv\Scripts\Activate.ps1 cannot be loaded ... running scripts is disabled` (Windows) | Run PowerShell as Administrator once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then try again. |
| You forgot to activate the environment | If commands fail with "No module named django", run the activate command from Step 3 first (look for `(.venv)` in your prompt). |
| Port 8000 is already in use | Run on another port: `python manage.py runserver 8001` and open http://127.0.0.1:8001/. |
| The site shows English on an English browser | Click **العربية** in the top bar to switch to Arabic (Arabic is the default for new visitors). |
| You want to start fresh | Delete the `db.sqlite3` file, then re-run `migrate` and `seed_caravans`. |

---

## Project layout

```
config/            settings (base/dev/prod), urls, wsgi/asgi
apps/
  core/            site settings, home/contact, staff dashboard
  accounts/        user accounts (with phone for WhatsApp)
  caravans/        caravans, amenities, images, public pages
  bookings/        the booking engine (services.py), payments, WhatsApp messages
  reviews/         customer reviews
templates/         HTML pages (right-to-left aware)
locale/ar/         Arabic translations
```

The booking logic lives in **`apps/bookings/services.py`**.

---

## How booking works (the essentials)

- **Time slots:** Morning 07:00–11:00, Day 12:00–20:00, Night from 21:00. Book one period or the
  full day.
- **Prices** (editable by staff): period 20 OMR, full day 50 OMR, refundable deposit 10 OMR.
- **No double-booking:** each booked slot is one row in the database with a unique rule, so the
  same caravan + date + period can never be booked twice — even if two people try at the same
  instant.
- **Hold:** an unconfirmed booking holds its slot for 30 minutes, then it's released.
- **Reviews:** only after a booking is completed, one per booking, shown after staff approval.

---

## Running the tests

```bash
pytest
```

This checks everything works, including the important "two people can't book the same slot"
guarantee. (71 tests.)

---

## Language (Arabic / English)

The site is **Arabic by default** (right-to-left) with an **English** toggle in the header.
If you change any text in the code and want to update the Arabic translation:

```bash
python manage.py makemessages -l ar --ignore='.venv/*'
# edit locale/ar/LC_MESSAGES/django.po
python manage.py compilemessages -l ar
```

(This needs the `gettext` tool: macOS `brew install gettext`, Ubuntu `sudo apt install gettext`.)

---

## Useful commands

```bash
python manage.py seed_caravans          # add settings + 10 sample caravans (safe to re-run)
python manage.py release_expired_holds  # free slots of unconfirmed bookings whose hold expired
python manage.py createsuperuser        # make another admin/staff user
```

In production, run `release_expired_holds` automatically every few minutes (a cron job — see
[DEPLOYMENT.md](DEPLOYMENT.md)).

---

## Not built yet (ready to add later)

These are intentionally left as clean extension points:

- **Online payment gateway** (Apple Pay / Thawani / Stripe) — add a provider in
  `apps/bookings/payments.py`.
- **Automatic WhatsApp sending** (Business API / Twilio) — add a notifier in
  `apps/bookings/notifications.py`. The message templates are already there.

---

## Putting it online (production)

For deploying to a real server (PostgreSQL, gunicorn, Nginx, HTTPS), see the full guide in
**[DEPLOYMENT.md](DEPLOYMENT.md)**.

---

## Settings reference (`.env`)

| Variable | Default | What it does |
|---|---|---|
| `SECRET_KEY` | a dev value | A secret string Django uses for security. **Set a long random one in production.** |
| `DEBUG` | `True` in dev | Shows detailed errors. Off in production. |
| `DB_ENGINE` | `sqlite` | Set to `postgres` to use PostgreSQL instead. |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` | — | PostgreSQL connection details. |
| `BOOKING_HOLD_MINUTES` | `30` | How long an unconfirmed booking holds its slot. |
| `ALLOWED_HOSTS` | — | Your domain(s) in production. |
