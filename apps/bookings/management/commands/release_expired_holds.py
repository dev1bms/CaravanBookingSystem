"""Release expired PENDING booking holds (build contract §2.4).

Run on a schedule (e.g. cron every few minutes)::

    python manage.py release_expired_holds
"""

from django.core.management.base import BaseCommand

from apps.bookings.services import release_expired_holds


class Command(BaseCommand):
    help = "Release expired PENDING booking holds, freeing their slots."

    def handle(self, *args, **options):
        released = release_expired_holds()
        self.stdout.write(
            self.style.SUCCESS(f"Released {released} expired hold(s).")
        )
