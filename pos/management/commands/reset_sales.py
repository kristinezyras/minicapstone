from django.core.management.base import BaseCommand, CommandError

from pos.reset import count_orders, reset_all_sales


class Command(BaseCommand):
    help = "Reset sales to zero: deletes ALL orders. Menu, photos, categories, add-ons and PIN are kept."

    def add_arguments(self, parser):
        parser.add_argument("--yes", action="store_true", help="Do not ask for confirmation.")

    def handle(self, *args, **options):
        self.stdout.write(f"This will permanently delete {count_orders()} order(s). "
                          "Total sales and number of drinks will go back to 0.")
        if not options["yes"] and input("Type RESET to continue: ").strip() != "RESET":
            raise CommandError("Cancelled. Nothing was changed.")
        try:
            _, backup = reset_all_sales()
        except RuntimeError as e:
            raise CommandError(str(e))
        self.stdout.write(self.style.SUCCESS(f"Done. Sales reset to 0. Backup saved as:\n  {backup}"))
