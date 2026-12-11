from django.core.management.base import BaseCommand

from pos.models import Category

NAMES = {1: "Coffee Based", 2: "Non Coffee Based", 3: "Signature Drinks", 4: "Others"}


class Command(BaseCommand):
    help = "Rename the first four categories (safe to run more than once)."

    def handle(self, *args, **options):
        for pk, name in NAMES.items():
            Category.objects.filter(pk=pk).update(name=name)
        self.stdout.write(self.style.SUCCESS("Categories renamed: " + ", ".join(NAMES.values())))
