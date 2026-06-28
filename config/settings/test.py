"""Settings for the pytest suite.

Key difference from dev: the SQLite *test* database is file-based rather than
in-memory. The booking concurrency test (§GATE 3e) spawns real threads, each
with its own DB connection; an in-memory SQLite database is not shared across
connections, so a file is required. Combined with the WAL + IMMEDIATE-transaction
OPTIONS inherited from base, this gives realistic single-winner concurrency.
"""

from .dev import *  # noqa: F401,F403

# Force a file-based test database (Django would otherwise use :memory:).
DATABASES["default"].setdefault("TEST", {})  # noqa: F405
DATABASES["default"]["TEST"]["NAME"] = str(BASE_DIR / "test_db.sqlite3")  # noqa: F405

# Faster hashing keeps the suite snappy.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
