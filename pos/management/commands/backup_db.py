from django.core.management.base import BaseCommand

from pos.reset import make_backup


class Command(BaseCommand):
    help = "Save a backup copy of the database (menu, sales, everything) in the 'backups' folder."

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f"Backup saved as:\n  {make_backup('backup')}"))
