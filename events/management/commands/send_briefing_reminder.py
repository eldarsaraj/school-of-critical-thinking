from django.core.management.base import BaseCommand

from events.emails import send_reminder_email
from events.models import EventRegistration


class Command(BaseCommand):
    help = "Send a manual reminder email to all registrants of a session"

    def add_arguments(self, parser):
        parser.add_argument("--session-id", type=int, required=True, help="EventSession ID to target")
        parser.add_argument("--label", type=str, default="early", choices=["30min", "today", "early", "24h", "1h"],
                            help="Reminder type: early (days before), 24h, or 1h")
        parser.add_argument("--dry-run", action="store_true", help="Preview recipients without sending")

    def handle(self, *args, **options):
        session_id = options["session_id"]
        label = options["label"]
        dry_run = options["dry_run"]

        registrations = EventRegistration.objects.filter(
            session_id=session_id,
        ).select_related("session")

        if not registrations.exists():
            self.stdout.write("No registrants found for this session.")
            return

        self.stdout.write(f"Found {registrations.count()} registrant(s) — label={label}:\n")

        for reg in registrations:
            self.stdout.write(f"  {reg.name} <{reg.email}>")

        if dry_run:
            self.stdout.write(self.style.WARNING("\nDry run — no emails sent."))
            return

        self.stdout.write("")
        sent = 0
        for reg in registrations:
            try:
                send_reminder_email(reg, label)
                sent += 1
                self.stdout.write(self.style.SUCCESS(f"  Sent to {reg.email}"))
            except Exception as e:
                self.stderr.write(self.style.ERROR(f"  Failed for {reg.email}: {e}"))

        self.stdout.write(f"\nDone. {sent}/{registrations.count()} emails sent.")
