# Deployment — Caravan Day

Production guide for a single Ubuntu/Debian server using **gunicorn** behind **Nginx** with
**Let's Encrypt** TLS and **PostgreSQL**. Adjust paths/users to your environment.

Assumptions: app at `/srv/caravan_day`, virtualenv at `/srv/caravan_day/.venv`, served as
`caravanday.example`.

---

## 1. System packages

```bash
sudo apt update
sudo apt install -y python3.12 python3.12-venv postgresql nginx gettext
```

## 2. PostgreSQL

```bash
sudo -u postgres psql <<'SQL'
CREATE DATABASE caravan_day;
CREATE USER caravan WITH PASSWORD 'change-me';
GRANT ALL PRIVILEGES ON DATABASE caravan_day TO caravan;
ALTER DATABASE caravan_day OWNER TO caravan;
SQL
```

## 3. App + dependencies

```bash
cd /srv/caravan_day
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt "gunicorn>=22.0" "psycopg[binary]>=3.2"
```

## 4. Environment

Create `/srv/caravan_day/.env` (never commit it):

```ini
SECRET_KEY=<openssl rand -base64 48>
DEBUG=False
ALLOWED_HOSTS=caravanday.example,www.caravanday.example

DB_ENGINE=postgres
DB_NAME=caravan_day
DB_USER=caravan
DB_PASSWORD=change-me
DB_HOST=127.0.0.1
DB_PORT=5432

SECURE_SSL_REDIRECT=True
```

## 5. Migrate, translations, static, seed

```bash
export DJANGO_SETTINGS_MODULE=config.settings.prod
.venv/bin/python manage.py migrate
.venv/bin/python manage.py compilemessages -l ar
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py seed_caravans   # optional sample data
.venv/bin/python manage.py check --deploy   # review: only SECRET_KEY warning should remain
```

---

## 6. gunicorn (systemd)

`/etc/systemd/system/caravanday.service`:

```ini
[Unit]
Description=Caravan Day (gunicorn)
After=network.target postgresql.service

[Service]
User=www-data
Group=www-data
WorkingDirectory=/srv/caravan_day
EnvironmentFile=/srv/caravan_day/.env
Environment=DJANGO_SETTINGS_MODULE=config.settings.prod
ExecStart=/srv/caravan_day/.venv/bin/gunicorn config.wsgi:application \
    --bind 127.0.0.1:8000 --workers 3 --timeout 60
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now caravanday
```

---

## 7. Nginx

`/etc/nginx/sites-available/caravanday`:

```nginx
server {
    listen 80;
    server_name caravanday.example www.caravanday.example;

    client_max_body_size 10M;   # caravan image uploads

    location /static/ {
        alias /srv/caravan_day/staticfiles/;
        expires 30d;
        access_log off;
    }
    location /media/ {
        alias /srv/caravan_day/media/;
        expires 7d;
    }
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;   # prod settings trust this for SSL
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/caravanday /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

WhiteNoise also serves `/static/` from the app, so the Nginx `static` block is an optional
optimisation. `media/` (uploads) must be served by Nginx (not WhiteNoise).

---

## 8. TLS (Let's Encrypt)

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d caravanday.example -d www.caravanday.example
```

Certbot adds the `listen 443 ssl` block and an HTTP→HTTPS redirect. With `SECURE_SSL_REDIRECT`,
`SECURE_PROXY_SSL_HEADER`, HSTS and secure cookies already set in `prod.py`, the site is HTTPS-only.

---

## 9. Booking-hold cron

Release abandoned PENDING holds every few minutes:

```cron
*/5 * * * * cd /srv/caravan_day && DJANGO_SETTINGS_MODULE=config.settings.prod /srv/caravan_day/.venv/bin/python manage.py release_expired_holds >> /var/log/caravan/holds.log 2>&1
```

---

## 10. Updating

```bash
cd /srv/caravan_day
git pull
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py compilemessages -l ar
.venv/bin/python manage.py collectstatic --noinput
sudo systemctl restart caravanday
```
