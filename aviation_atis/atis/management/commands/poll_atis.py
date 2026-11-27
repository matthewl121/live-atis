import logging
from django.conf import settings
from django.core.management.base import BaseCommand
from atis.services import poll_airport

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

class Command(BaseCommand):
    help = "Fetch ATIS for configured airports and store only changed reports."

    def add_arguments(self, parser):
        parser.add_argument("--airport", help="Poll a single airport instead of WATCH_AIRPORTS.")

    def handle(self, *args, **options):
        airports = [options["airport"].upper()] if options["airport"] else settings.WATCH_AIRPORTS
        for airport in airports:
            result = poll_airport(airport)
            if result["ok"]:
                state = "changed" if result["changed"] else "unchanged"
                self.stdout.write(self.style.SUCCESS(f"{airport}: {state}"))
            else:
                self.stderr.write(self.style.ERROR(f"{airport}: poll failed"))
