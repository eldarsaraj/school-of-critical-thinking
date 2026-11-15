import os

from django.core.management.base import BaseCommand

from events.emails import send_followup_email
from events.models import EventRegistration


class Command(BaseCommand):
    help = "Send post-briefing follow-up email to all registrants of a session"

    def add_arguments(self, parser):
        parser.add_argument("--session-id", type=int, required=True, help="EventSession ID to target")
        parser.add_argument("--dry-run", action="store_true", help="Preview recipients without sending")
        parser.add_argument("--attachment", type=str, help="Path to file to attach (e.g. slides PDF)")

    def handle(self, *args, **options):
        session_id = options["session_id"]
        dry_run = options["dry_run"]
        attachment_path = options.get("attachment")

        if attachment_path and not os.path.isfile(attachment_path):
            self.stderr.write(self.style.ERROR(f"Attachment not found: {attachment_path}"))
            return

        registrations = EventRegistration.objects.filter(
            session_id=session_id,
            followup_sent=False,
        ).select_related("session")

        if not registrations.exists():
            self.stdout.write("No unsent registrants found for this session.")
            return

        self.stdout.write(f"Found {registrations.count()} registrant(s) to email:\n")

        for reg in registrations:
            self.stdout.write(f"  {reg.name} <{reg.email}>")

        if dry_run:
            self.stdout.write(self.style.WARNING("\nDry run — no emails sent."))
            return

        self.stdout.write("")
        sent = 0
        for reg in registrations:
            try:
                send_followup_email(reg, attachment_path=attachment_path)
                reg.followup_sent = True
                reg.save(update_fields=["followup_sent"])
                sent += 1
                self.stdout.write(self.style.SUCCESS(f"  Sent to {reg.email}"))
            except Exception as e:
                self.stderr.write(self.style.ERROR(f"  Failed for {reg.email}: {e}"))

        self.stdout.write(f"\nDone. {sent}/{registrations.count()} emails sent.")
