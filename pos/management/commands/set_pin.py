from getpass import getpass
from django.core.management.base import BaseCommand, CommandError
from pos.models import User
from pos.pins import new_pin


class Command(BaseCommand):
    help = "Change the admin PIN (4 digits)."

    def handle(self, *args, **options):
        pin = getpass("New 4-digit PIN: ")
        if not (len(pin) == 4 and pin.isdigit()):
            raise CommandError("The PIN must be exactly 4 digits.")
        if pin != getpass("Type it again: "):
            raise CommandError("The PINs do not match.")
        salt, digest = new_pin(pin)
        User.objects.filter(role="admin").update(
            pin_salt=salt, pin_hash=digest, failed_attempts=0, locked_until=None)
        self.stdout.write("Admin PIN changed.")
