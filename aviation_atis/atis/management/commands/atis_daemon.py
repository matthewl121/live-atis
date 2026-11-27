import logging
import time
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from atis.services import poll_airport

logger = logging.getLogger("atis")


class Command(BaseCommand):
    help = "Poll configured airports for ATIS updates at minute 54 of each hour."

    def add_arguments(self, parser):
        parser.add_argument(
            "--airport",
            help="Poll only this airport."
        )

    def seconds_until_next_poll(self):
        now = timezone.localtime()

        next_poll = now.replace(
            minute=54,
            second=0,
            microsecond=0
        )

        if now >= next_poll:
            next_poll += timedelta(hours=1)

        return (next_poll - now).total_seconds(), next_poll

    def handle(self, *args, **options):
        airports = (
            [options["airport"].upper()]
            if options["airport"]
            else settings.WATCH_AIRPORTS
        )

        self.stdout.write(self.style.SUCCESS(
            f"ATIS scheduler started for {', '.join(airports)}. "
            "Polling at minute :54 of every hour. Ctrl+C to stop."
        ))

        while True:
            wait_seconds, next_poll = self.seconds_until_next_poll()

            self.stdout.write(
                f"Next ATIS poll scheduled for "
                f"{timezone.localtime(next_poll).strftime('%Y-%m-%d %H:%M:%S')}"
            )

            try:
                time.sleep(wait_seconds)

                self.stdout.write(self.style.NOTICE(
                    f"Polling ATIS at {timezone.localtime().strftime('%H:%M:%S')}..."
                ))

                for airport in airports:
                    try:
                        result = poll_airport(airport)

                        if result["ok"]:
                            msg = (
                                f"{airport}: "
                                f"{'NEW ATIS' if result['changed'] else 'unchanged'}"
                            )
                            self.stdout.write(msg)
                        else:
                            self.stderr.write(
                                f"{airport}: fetch failed; see logs"
                            )

                    except Exception:
                        logger.exception("Error polling %s", airport)
                        self.stderr.write(
                            f"{airport}: unexpected polling error"
                        )

            except KeyboardInterrupt:
                self.stdout.write(self.style.WARNING(
                    "\nATIS polling stopped."
                ))
                break