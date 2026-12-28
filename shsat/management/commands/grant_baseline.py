from django.core.management.base import BaseCommand, CommandError

from shsat.models import Parent


class Command(BaseCommand):
    help = "Grant baseline-only test access to a parent by email address."

    def add_arguments(self, parser):
        parser.add_argument("email", type=str, help="The parent's email address")

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        try:
            parent = Parent.objects.get(user__email__iexact=email)
        except Parent.DoesNotExist:
            raise CommandError(f"No parent found with email: {email}")

        if parent.baseline_access:
            self.stdout.write(f"{email} already has baseline access.")
            return

        parent.baseline_access = True
        parent.save(update_fields=["baseline_access"])
        self.stdout.write(self.style.SUCCESS(f"Granted baseline access to {email}."))
