from django.core.management.base import BaseCommand, CommandError

from pos.reset import count_orders, reset_all_sales


class Command(BaseCommand):
    help = ("Reset sales to zero WITHOUT saving a backup first (the old sales cannot be recovered). "
            "Afterwards a backup of the freshly reset database is saved in the 'backups' folder.")

    def add_arguments(self, parser):
        parser.add_argument("--yes", action="store_true", help="Do not ask for confirmation.")

    def handle(self, *args, **options):
        self.stdout.write(f"This deletes {count_orders()} order(s) for good. No backup of the old sales is made.")
        if not options["yes"] and input("Type RESET to continue: ").strip() != "RESET":
            raise CommandError("Cancelled. Nothing was changed.")
        try:
            deleted, backup = reset_all_sales(backup_before=False, backup_after=True)
        except RuntimeError as e:
            raise CommandError(str(e))
        self.stdout.write(self.style.SUCCESS(
            f"Done. {deleted} order(s) deleted, sales are now 0.\n"
            f"Backup of the reset database saved as:\n  {backup}"))
